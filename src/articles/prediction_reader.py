from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.common.sqlite_connection import sqlite_connection


MARK_ORDER = {
    "\u25ce": 0,
    "\u25cb": 1,
    "\u25b2": 2,
    "\u25b3": 3,
    "\u2606": 4,
}


class ArticlePredictionReader:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self._db_path = db_path

    def get_race_prediction_input(
        self,
        prediction_run_id: str,
        race_id: str,
        agent_id: str = "index_agent_v0",
    ) -> dict[str, Any]:
        with sqlite_connection(self._db_path) as connection:
            race_row = connection.execute(
                """
                SELECT
                  race_id,
                  date,
                  course_name,
                  race_no,
                  race_name,
                  surface,
                  distance,
                  track_condition,
                  weather,
                  class_name,
                  field_size
                FROM races
                WHERE race_id = ?
                """,
                [race_id],
            ).fetchone()
            if race_row is None:
                raise ValueError(f"Race not found: {race_id}")

            prediction_rows = connection.execute(
                """
                SELECT
                  ap.prediction_run_id,
                  ap.race_id,
                  ap.horse_id,
                  ap.mark,
                  ap.predicted_rank,
                  ap.evaluation_summary,
                  ap.metadata_json,
                  ap.positive_reasons,
                  ap.negative_reasons,
                  ap.recommended_flag,
                  ap.hidden_pick_flag,
                  ap.eliminate_flag,
                  ap.confidence,
                  s.raw_score,
                  s.normalized_score,
                  s.rank AS strength_rank_score_table,
                  COALESCE(e.horse_no, rc.horse_no) AS horse_no,
                  COALESCE(e.frame_no, rc.frame_no) AS frame_no,
                  COALESCE(e.jockey_name, rc.jockey_name) AS jockey_name,
                  COALESCE(e.trainer_name, rc.trainer_name) AS trainer_name,
                  COALESCE(h.horse_name, rc.horse_name) AS horse_name,
                  r.popularity,
                  r.win_odds,
                  r.finish_position
                FROM agent_predictions ap
                INNER JOIN agent_scores s
                  ON s.prediction_run_id = ap.prediction_run_id
                 AND s.race_id = ap.race_id
                 AND s.horse_id = ap.horse_id
                 AND s.agent_id = ap.agent_id
                LEFT JOIN entries e
                  ON e.race_id = ap.race_id
                 AND e.horse_id = ap.horse_id
                LEFT JOIN racecard_entries rc
                  ON rc.race_id = ap.race_id
                 AND rc.horse_id = ap.horse_id
                 AND rc.snapshot_id = (
                   SELECT snapshot_id
                     FROM racecard_snapshots
                    WHERE race_id = ap.race_id
                    ORDER BY captured_at DESC
                    LIMIT 1
                 )
                LEFT JOIN horses h
                  ON h.horse_id = ap.horse_id
                LEFT JOIN results r
                  ON r.race_id = ap.race_id
                 AND r.horse_id = ap.horse_id
                WHERE ap.prediction_run_id = ?
                  AND ap.race_id = ?
                  AND ap.agent_id = ?
                ORDER BY e.horse_no
                """,
                [prediction_run_id, race_id, agent_id],
            ).fetchall()

        if not prediction_rows:
            raise ValueError(
                f"Prediction rows not found: prediction_run_id={prediction_run_id}, race_id={race_id}, agent_id={agent_id}"
            )

        predictions = [self._map_prediction_row(row) for row in prediction_rows]
        predictions.sort(key=self._prediction_sort_key)

        return {
            "prediction_run_id": prediction_run_id,
            "agent_id": agent_id,
            "race": {
                "race_id": race_row["race_id"],
                "date": race_row["date"],
                "course": race_row["course_name"],
                "race_number": race_row["race_no"],
                "race_name": race_row["race_name"],
                "surface": race_row["surface"],
                "distance": race_row["distance"],
                "track_condition": race_row["track_condition"],
                "weather": race_row["weather"],
                "class_name": race_row["class_name"],
                "field_size": race_row["field_size"],
            },
            "predictions": predictions,
        }

    @staticmethod
    def _map_prediction_row(row: Any) -> dict[str, Any]:
        metadata = _parse_metadata_json(row["metadata_json"])
        strength_rank = _to_int(metadata.get("strength_rank"), row["strength_rank_score_table"])

        return {
            "mark": row["mark"],
            "metadata": metadata,
            "horse_id": row["horse_id"],
            "horse_no": row["horse_no"],
            "frame_no": row["frame_no"],
            "horse_name": row["horse_name"] or row["horse_id"],
            "jockey_name": row["jockey_name"],
            "trainer_name": row["trainer_name"],
            "strength_score": _to_float(metadata.get("strength_score"), row["raw_score"]),
            "strength_rank": strength_rank,
            "normalized_score": _to_float(metadata.get("normalized_score"), row["normalized_score"]),
            "value_score": _to_float(metadata.get("value_score")),
            "value_rank": _to_int(metadata.get("value_rank")),
            "popularity": _to_int(row["popularity"]),
            "popularity_rank": _to_int(metadata.get("popularity_rank"), row["popularity"]),
            "win_odds": _to_float(row["win_odds"]),
            "confidence": _to_float(row["confidence"]),
            "feature_confidence": _to_float(metadata.get("feature_confidence")),
            "recent_n_runs": _to_int(metadata.get("recent_n_runs")),
            "days_since_last_race": _to_int(metadata.get("days_since_last_race")),
            "finish_position": _to_int(row["finish_position"]),
            "evaluation_summary": row["evaluation_summary"],
            "positive_reasons": row["positive_reasons"],
            "negative_reasons": row["negative_reasons"],
            "recommended_flag": bool(row["recommended_flag"]),
            "hidden_pick_flag": bool(row["hidden_pick_flag"]),
            "eliminate_flag": bool(row["eliminate_flag"]),
            "danger_flag": bool(metadata.get("danger_flag", False)),
            "agent_components": metadata.get("components") if isinstance(metadata.get("components"), dict) else None,
            "available_agent_count": _to_int(metadata.get("available_agent_count")),
            "agreement_rank1_count": _to_int(metadata.get("agreement_rank1_count")),
            "agreement_top3_count": _to_int(metadata.get("agreement_top3_count")),
            "supervisor_confidence": _to_float(metadata.get("supervisor_confidence")),
        }

    @staticmethod
    def _prediction_sort_key(prediction: dict[str, Any]) -> tuple[int, int, int, int]:
        mark_priority = MARK_ORDER.get(prediction["mark"] or "", 9)
        strength_rank = prediction["strength_rank"] if prediction["strength_rank"] is not None else 999
        value_rank = prediction["value_rank"] if prediction["value_rank"] is not None else 999
        horse_no = prediction["horse_no"] if prediction["horse_no"] is not None else 999
        return (mark_priority, strength_rank, value_rank, horse_no)


def _parse_metadata_json(value: object) -> dict[str, object]:
    if value is None:
        return {}
    if isinstance(value, bytes):
        value = value.decode("utf-8")
    if not isinstance(value, str) or not value.strip():
        return {}
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _to_float(*values: object) -> float | None:
    for value in values:
        if value is None:
            continue
        try:
            return float(value)
        except (TypeError, ValueError):
            continue
    return None


def _to_int(*values: object) -> int | None:
    for value in values:
        if value is None:
            continue
        try:
            return int(value)
        except (TypeError, ValueError):
            continue
    return None
