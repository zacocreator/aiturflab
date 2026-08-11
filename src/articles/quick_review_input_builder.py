from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any


MARK_NAME_MAP = {
    "\u25ce": "honmei",
    "\u25cb": "taikou",
    "\u25b2": "value",
    "\u25b3": "delta",
    "\u2606": "star",
}


class QuickReviewInputBuilder:
    def __init__(self, db_path: str | Path) -> None:
        self._db_path = str(db_path)

    def build(self, quick_validation_run_id: str) -> dict[str, Any]:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        try:
            run = self._load_run(conn, quick_validation_run_id)
            result = self._load_result(conn, quick_validation_run_id)
            race = self._load_race(conn, run["race_id"])
            predictions = self._load_predictions(
                conn,
                run["prediction_run_id"],
                run["race_id"],
                run["agent_id"] or "index_agent_v0",
            )
            quick_runners = self._load_quick_runners(
                conn,
                quick_result_snapshot_id=run["quick_result_snapshot_id"],
                race_id=run["race_id"],
            )
            quick_payouts = self._load_quick_payouts(
                conn,
                quick_result_snapshot_id=run["quick_result_snapshot_id"],
                race_id=run["race_id"],
            )

            runner_by_horse = {row["horse_id"]: row for row in quick_runners if row.get("horse_id")}
            marked_predictions = [
                self._build_marked_prediction(row, runner_by_horse.get(row["horse_id"]))
                for row in predictions
                if row["mark"] in MARK_NAME_MAP
            ]

            result_dict = None if result is None else dict(result)
            result_summary = parse_json_object(None if result_dict is None else result_dict.get("marks_hit_summary_json"))
            return {
                "quick_validation": {
                    "quick_validation_run_id": run["quick_validation_run_id"],
                    "prediction_run_id": run["prediction_run_id"],
                    "agent_id": run["agent_id"] or "index_agent_v0",
                    "quick_result_snapshot_id": run["quick_result_snapshot_id"],
                    "race_id": run["race_id"],
                    "validation_version": run["validation_version"],
                    "status": run["status"],
                    "created_at": run["created_at"],
                },
                "race": race,
                "result_summary": {
                    "top_pick_horse_id": None if result_dict is None else result_dict["top_pick_horse_id"],
                    "top_pick_finish_position": None if result_dict is None else result_dict["top_pick_finish_position"],
                    "top_pick_win": 0 if result_dict is None else result_dict["top_pick_win"],
                    "top_pick_place": 0 if result_dict is None else result_dict["top_pick_place"],
                    "marked_horses_in_top3": 0 if result_dict is None else result_dict["marked_horses_in_top3"],
                    "winner_mark": None if result_dict is None else result_dict["winner_mark"],
                    "winner_mark_name": MARK_NAME_MAP.get(None if result_dict is None else result_dict["winner_mark"]),
                    "quick_review_summary": None if result_dict is None else result_dict["quick_review_summary"],
                    "details": result_summary,
                },
                "marked_predictions": marked_predictions,
                "top_finishers": quick_runners[:5],
                "payouts": quick_payouts,
                "article_context": self._build_context(marked_predictions, result_summary, result),
            }
        finally:
            conn.close()

    @staticmethod
    def _load_run(conn: sqlite3.Connection, quick_validation_run_id: str) -> sqlite3.Row:
        row = conn.execute(
            """
            SELECT *
              FROM quick_validation_runs
             WHERE quick_validation_run_id = ?
            """,
            [quick_validation_run_id],
        ).fetchone()
        if row is None:
            raise ValueError(f"quick_validation_run not found: {quick_validation_run_id}")
        return row

    @staticmethod
    def _load_result(conn: sqlite3.Connection, quick_validation_run_id: str) -> sqlite3.Row | None:
        return conn.execute(
            """
            SELECT *
              FROM quick_validation_results
             WHERE quick_validation_run_id = ?
            """,
            [quick_validation_run_id],
        ).fetchone()

    @staticmethod
    def _load_race(conn: sqlite3.Connection, race_id: str) -> dict[str, Any]:
        row = conn.execute(
            """
            SELECT race_id, date, course_name, race_no, race_name, surface, distance, track_condition
              FROM races
             WHERE race_id = ?
            """,
            [race_id],
        ).fetchone()
        if row is None:
            return {
                "race_id": race_id,
                "date": None,
                "course_name": None,
                "race_number": None,
                "race_name": None,
                "surface": None,
                "distance": None,
                "track_condition": None,
            }
        return {
            "race_id": row["race_id"],
            "date": row["date"],
            "course_name": row["course_name"],
            "race_number": row["race_no"],
            "race_name": row["race_name"],
            "surface": row["surface"],
            "distance": row["distance"],
            "track_condition": row["track_condition"],
        }

    @staticmethod
    def _load_predictions(
        conn: sqlite3.Connection,
        prediction_run_id: str,
        race_id: str,
        agent_id: str,
    ) -> list[dict[str, Any]]:
        rows = conn.execute(
            """
            SELECT
              ap.horse_id,
              ap.mark,
              ap.predicted_rank,
              ap.confidence,
              ap.evaluation_summary,
              ap.positive_reasons,
              ap.negative_reasons,
              ap.metadata_json,
              COALESCE(h.horse_name, rc.horse_name, ap.horse_id) AS horse_name,
              COALESCE(e.horse_no, rc.horse_no) AS horse_no
            FROM agent_predictions ap
            LEFT JOIN horses h ON h.horse_id = ap.horse_id
            LEFT JOIN entries e
              ON e.race_id = ap.race_id
             AND e.horse_id = ap.horse_id
            LEFT JOIN racecard_entries rc
              ON rc.race_id = ap.race_id
             AND rc.horse_id = ap.horse_id
            WHERE ap.prediction_run_id = ?
              AND ap.race_id = ?
              AND ap.agent_id = ?
            ORDER BY ap.predicted_rank, COALESCE(e.horse_no, rc.horse_no), ap.horse_id
            """,
            [prediction_run_id, race_id, agent_id],
        ).fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    def _load_quick_runners(
        conn: sqlite3.Connection,
        *,
        quick_result_snapshot_id: str,
        race_id: str,
    ) -> list[dict[str, Any]]:
        rows = conn.execute(
            """
            SELECT horse_no, horse_id, horse_name, finish_position, popularity, win_odds, status
              FROM quick_result_runners
             WHERE quick_result_snapshot_id = ?
               AND race_id = ?
             ORDER BY
               CASE WHEN finish_position IS NULL THEN 999 ELSE finish_position END,
               horse_no
            """,
            [quick_result_snapshot_id, race_id],
        ).fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    def _load_quick_payouts(
        conn: sqlite3.Connection,
        *,
        quick_result_snapshot_id: str,
        race_id: str,
    ) -> list[dict[str, Any]]:
        rows = conn.execute(
            """
            SELECT bet_type, selection_key, payout
              FROM quick_result_payouts
             WHERE quick_result_snapshot_id = ?
               AND race_id = ?
             ORDER BY bet_type, selection_key
            """,
            [quick_result_snapshot_id, race_id],
        ).fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    def _build_marked_prediction(
        prediction: dict[str, Any],
        runner: dict[str, Any] | None,
    ) -> dict[str, Any]:
        metadata = parse_json_object(prediction.get("metadata_json"))
        finish_position = None if runner is None else runner.get("finish_position")
        return {
            "mark": prediction["mark"],
            "mark_name": MARK_NAME_MAP.get(prediction["mark"]),
            "horse_id": prediction["horse_id"],
            "horse_no": prediction["horse_no"],
            "horse_name": runner.get("horse_name") if runner is not None and runner.get("horse_name") else prediction["horse_name"],
            "predicted_rank": prediction["predicted_rank"],
            "finish_position": finish_position,
            "hit_win": int(finish_position == 1),
            "hit_place": int(finish_position is not None and finish_position <= 3),
            "popularity": None if runner is None else runner.get("popularity"),
            "win_odds": None if runner is None else runner.get("win_odds"),
            "confidence": prediction["confidence"],
            "strength_score": metadata.get("strength_score"),
            "value_score": metadata.get("value_score"),
            "evaluation_summary": prediction["evaluation_summary"],
            "positive_reasons": parse_reason_list(prediction.get("positive_reasons")),
            "negative_reasons": parse_reason_list(prediction.get("negative_reasons")),
            "result_status": None if runner is None else runner.get("status"),
        }

    @staticmethod
    def _build_context(
        marked_predictions: list[dict[str, Any]],
        result_summary: dict[str, Any],
        result: sqlite3.Row | None,
    ) -> dict[str, Any]:
        honmei = next((row for row in marked_predictions if row["mark_name"] == "honmei"), None)
        top_pick_finish = None if result is None else result["top_pick_finish_position"]
        return {
            "has_honmei": honmei is not None,
            "honmei_finish_position": top_pick_finish,
            "honmei_hit_win": bool(result_summary.get("top_pick_win")),
            "honmei_hit_place": bool(result_summary.get("top_pick_place")),
            "marked_horses_in_top3": result_summary.get("marked_horses_in_top3", 0),
            "winner_mark_name": result_summary.get("winner_mark_name"),
            "review_tone": classify_review_tone(result_summary, top_pick_finish),
        }


def classify_review_tone(result_summary: dict[str, Any], top_pick_finish: int | None) -> str:
    if result_summary.get("top_pick_win"):
        return "hit_win"
    if result_summary.get("top_pick_place"):
        return "hit_place"
    if top_pick_finish is None:
        return "top_pick_no_finish"
    if result_summary.get("marked_horses_in_top3", 0) > 0:
        return "partial_hit"
    return "miss"


def parse_json_object(value: object) -> dict[str, Any]:
    if not isinstance(value, str) or not value:
        return {}
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def parse_reason_list(value: object) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, str):
        return [str(value)]
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return [value]
    if isinstance(parsed, list):
        return [str(item) for item in parsed]
    return [str(parsed)]
