from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.common.sqlite_connection import sqlite_connection
from src.validation.schema import ensure_validation_schema


MARK_MAIN = "\u25ce"
MARK_SECOND = "\u25cb"
MARK_VALUE = "\u25b2"
MARK_DELTA = "\u25b3"
MARK_STAR = "\u2606"
VISIBLE_MARKS = {MARK_MAIN, MARK_SECOND, MARK_VALUE, MARK_DELTA, MARK_STAR}
MARK_NAME_MAP = {
    MARK_MAIN: "honmei",
    MARK_SECOND: "taikou",
    MARK_VALUE: "value",
    MARK_DELTA: "delta",
    MARK_STAR: "star",
}


@dataclass(frozen=True)
class SavedValidationResult:
    validation_run_id: str
    race_count: int
    horse_count: int
    mark_counts: list[dict[str, Any]]
    strength_rank_1: dict[str, Any]


class PredictionValidator:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self._db_path = db_path

    def save_validation(
        self,
        prediction_run_id: str,
        agent_id: str = "index_agent_v0",
        validation_version: str = "validation_v0.1.0",
        validation_run_id: str | None = None,
    ) -> SavedValidationResult:
        validation_run_id = validation_run_id or build_validation_run_id(prediction_run_id)
        now = utc_now()
        rows = self._load_prediction_rows(prediction_run_id, agent_id)
        payout_map = self._load_payout_map(rows)
        versions = self._load_prediction_versions(prediction_run_id)

        race_payloads = self._build_race_payloads(
            rows=rows,
            payout_map=payout_map,
            validation_run_id=validation_run_id,
            prediction_run_id=prediction_run_id,
            agent_id=agent_id,
            validation_version=validation_version,
            created_at=now,
        )
        horse_payloads = self._build_horse_payloads(
            rows=rows,
            validation_run_id=validation_run_id,
            prediction_run_id=prediction_run_id,
            agent_id=agent_id,
            validation_version=validation_version,
            created_at=now,
        )

        with sqlite_connection(self._db_path) as connection:
            ensure_validation_schema(connection)
            connection.execute(
                """
                INSERT INTO validation_runs (
                  validation_run_id, prediction_run_id, validation_version, target_prediction_version,
                  target_feature_version, run_mode, status, started_at, finished_at,
                  error_message, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(validation_run_id) DO UPDATE SET
                  prediction_run_id=excluded.prediction_run_id,
                  validation_version=excluded.validation_version,
                  target_prediction_version=excluded.target_prediction_version,
                  target_feature_version=excluded.target_feature_version,
                  run_mode=excluded.run_mode,
                  status=excluded.status,
                  started_at=excluded.started_at,
                  finished_at=excluded.finished_at,
                  error_message=excluded.error_message,
                  updated_at=excluded.updated_at
                """,
                [
                    validation_run_id,
                    prediction_run_id,
                    validation_version,
                    versions["prediction_version"],
                    versions["feature_version"],
                    "manual_saved_validation",
                    "running",
                    now,
                    None,
                    None,
                    now,
                    now,
                ],
            )
            connection.execute(
                "DELETE FROM validation_race_results WHERE validation_run_id = ?",
                [validation_run_id],
            )
            connection.execute(
                "DELETE FROM validation_horse_results WHERE validation_run_id = ?",
                [validation_run_id],
            )
            connection.executemany(
                """
                INSERT INTO validation_race_results (
                  validation_run_id, race_id, prediction_run_id, agent_id,
                  top_pick_horse_id, top_pick_finish_position, top_pick_hit_win, top_pick_hit_place,
                  marks_hit_summary, total_stake, total_payout, return_rate, result_summary,
                  validation_comment, validation_version, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                race_payloads,
            )
            connection.executemany(
                """
                INSERT INTO validation_horse_results (
                  validation_run_id, race_id, prediction_run_id, agent_id, horse_id, mark,
                  predicted_rank, actual_finish_position, popularity, win_odds, hit_win, hit_place,
                  evaluation_result, validation_version, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                horse_payloads,
            )
            connection.execute(
                """
                UPDATE validation_runs
                SET status = ?, finished_at = ?, updated_at = ?
                WHERE validation_run_id = ?
                """,
                ["succeeded", now, now, validation_run_id],
            )
            connection.commit()

        summary = self.build_summary(prediction_run_id=prediction_run_id, agent_id=agent_id)
        return SavedValidationResult(
            validation_run_id=validation_run_id,
            race_count=len({row["race_id"] for row in rows}),
            horse_count=len(rows),
            mark_counts=summary["mark_counts"],
            strength_rank_1=summary["strength_rank_1"],
        )

    def build_summary(self, prediction_run_id: str, agent_id: str = "index_agent_v0") -> dict[str, Any]:
        rows = self._load_prediction_rows(prediction_run_id, agent_id)
        payout_map = self._load_payout_map(rows)
        mark_counts = Counter((row["mark"] or "(none)") for row in rows)
        return {
            "prediction_run_id": prediction_run_id,
            "agent_id": agent_id,
            "agent_scores_count": len(rows),
            "agent_predictions_count": len(rows),
            "mark_counts": [
                {
                    "mark": key,
                    "mark_name": None if key == "(none)" else MARK_NAME_MAP.get(key),
                    "mark_unicode_escape": "" if key == "(none)" else key.encode("unicode_escape").decode(),
                    "count": mark_counts[key],
                }
                for key in sorted(mark_counts)
            ],
            "strength_rank_1": self._bucket_summary(rows, payout_map, lambda row: row["strength_rank"] == 1),
            "value_rank_1": self._bucket_summary(rows, payout_map, lambda row: row["value_rank"] == 1),
            "mark_main": self._bucket_summary(rows, payout_map, lambda row: row["mark"] == MARK_MAIN),
            "mark_second": self._bucket_summary(rows, payout_map, lambda row: row["mark"] == MARK_SECOND),
            "mark_value": self._bucket_summary(rows, payout_map, lambda row: row["mark"] == MARK_VALUE),
            "mark_delta": self._bucket_summary(rows, payout_map, lambda row: row["mark"] == MARK_DELTA),
            "mark_star": self._bucket_summary(rows, payout_map, lambda row: row["mark"] == MARK_STAR),
            "avg_finish_by_strength_rank": self._avg_finish_by_rank(rows, "strength_rank"),
            "avg_finish_by_value_rank": self._avg_finish_by_rank(rows, "value_rank"),
        }

    def _load_prediction_rows(self, prediction_run_id: str, agent_id: str) -> list[dict[str, Any]]:
        sql = """
            SELECT
              ap.prediction_run_id,
              ap.race_id,
              ap.horse_id,
              ap.mark,
              ap.predicted_rank,
              ap.metadata_json,
              ap.recommended_flag,
              ap.hidden_pick_flag,
              ap.eliminate_flag,
              ap.confidence,
              s.rank AS strength_rank,
              s.raw_score,
              s.normalized_score,
              e.horse_no,
              r.date,
              rs.finish_position,
              rs.popularity,
              rs.win_odds
            FROM agent_predictions ap
            INNER JOIN agent_scores s
              ON s.prediction_run_id = ap.prediction_run_id
             AND s.race_id = ap.race_id
             AND s.horse_id = ap.horse_id
             AND s.agent_id = ap.agent_id
            INNER JOIN entries e
              ON e.race_id = ap.race_id
             AND e.horse_id = ap.horse_id
            INNER JOIN races r
              ON r.race_id = ap.race_id
            INNER JOIN results rs
              ON rs.race_id = ap.race_id
             AND rs.horse_id = ap.horse_id
            WHERE ap.prediction_run_id = ?
              AND ap.agent_id = ?
            ORDER BY r.date, ap.race_id, e.horse_no
        """
        with sqlite_connection(self._db_path) as connection:
            rows = connection.execute(sql, [prediction_run_id, agent_id]).fetchall()

        result: list[dict[str, Any]] = []
        for row in rows:
            metadata = parse_metadata_json(row["metadata_json"])
            result.append(
                {
                    "prediction_run_id": row["prediction_run_id"],
                    "race_id": row["race_id"],
                    "horse_id": row["horse_id"],
                    "mark": row["mark"],
                    "predicted_rank": int_or_none(row["predicted_rank"]),
                    "recommended_flag": int_or_none(row["recommended_flag"]),
                    "hidden_pick_flag": int_or_none(row["hidden_pick_flag"]),
                    "eliminate_flag": int_or_none(row["eliminate_flag"]),
                    "confidence": float_or_none(row["confidence"]),
                    "strength_rank": int_or_none(metadata.get("strength_rank"), row["strength_rank"]),
                    "raw_score": float_or_none(metadata.get("strength_score"), row["raw_score"]),
                    "normalized_score": float_or_none(metadata.get("normalized_score"), row["normalized_score"]),
                    "value_score": float_or_none(metadata.get("value_score")),
                    "value_rank": int_or_none(metadata.get("value_rank")),
                    "horse_no": int(row["horse_no"]),
                    "date": row["date"],
                    "finish_position": int_or_none(row["finish_position"]),
                    "popularity": int_or_none(row["popularity"]),
                    "win_odds": float_or_none(row["win_odds"]),
                    "danger_flag": bool(metadata.get("danger_flag", False)),
                }
            )
        return result

    def _load_payout_map(self, rows: list[dict[str, Any]]) -> dict[tuple[str, str, str], int]:
        race_ids = sorted({str(row["race_id"]) for row in rows})
        if not race_ids:
            return {}
        placeholders = ",".join(["?"] * len(race_ids))
        sql = f"""
            SELECT race_id, bet_type, selection_key, payout
            FROM payouts
            WHERE race_id IN ({placeholders})
              AND bet_type IN ('WIN', 'PLACE')
        """
        with sqlite_connection(self._db_path) as connection:
            payout_rows = connection.execute(sql, race_ids).fetchall()
        return {
            (row["race_id"], row["bet_type"], row["selection_key"]): int(row["payout"])
            for row in payout_rows
        }

    def _load_prediction_versions(self, prediction_run_id: str) -> dict[str, str | None]:
        with sqlite_connection(self._db_path) as connection:
            row = connection.execute(
                """
                SELECT prediction_version, feature_version
                FROM prediction_runs
                WHERE prediction_run_id = ?
                """,
                [prediction_run_id],
            ).fetchone()
        if row is None:
            return {"prediction_version": None, "feature_version": None}
        return {
            "prediction_version": row["prediction_version"],
            "feature_version": row["feature_version"],
        }

    def _build_race_payloads(
        self,
        *,
        rows: list[dict[str, Any]],
        payout_map: dict[tuple[str, str, str], int],
        validation_run_id: str,
        prediction_run_id: str,
        agent_id: str,
        validation_version: str,
        created_at: str,
    ) -> list[tuple[Any, ...]]:
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in rows:
            grouped[str(row["race_id"])].append(row)

        payloads: list[tuple[Any, ...]] = []
        for race_id, race_rows in grouped.items():
            ranked = sorted(
                race_rows,
                key=lambda row: (
                    row["predicted_rank"] if row["predicted_rank"] is not None else 999,
                    row["horse_no"],
                ),
            )
            top_pick = ranked[0] if ranked else None
            marked_rows = [row for row in race_rows if row["mark"] in VISIBLE_MARKS]

            total_payout = 0
            for row in marked_rows:
                if row["mark"] is None:
                    continue
                horse_key = f"{int(row['horse_no']):02d}"
                total_payout += payout_map.get((race_id, "WIN", horse_key), 0)

            winner = next((row for row in race_rows if row["finish_position"] == 1), None)
            winner_mark = None if winner is None else winner["mark"]

            marks_hit_summary = json.dumps(
                {
                    "top_pick_win": int(top_pick is not None and top_pick["finish_position"] == 1),
                    "top_pick_place": int(
                        top_pick is not None
                        and top_pick["finish_position"] is not None
                        and top_pick["finish_position"] <= 3
                    ),
                    "marked_horses_in_top3": sum(
                        1
                        for row in marked_rows
                        if row["finish_position"] is not None and row["finish_position"] <= 3
                    ),
                    "winner_mark": winner_mark,
                    "winner_mark_name": MARK_NAME_MAP.get(winner_mark),
                    "has_honmei": any(row["mark"] == MARK_MAIN for row in marked_rows),
                    "has_value_pick": any(row["mark"] in {MARK_VALUE, MARK_STAR} for row in marked_rows),
                },
                ensure_ascii=False,
                sort_keys=True,
            )

            total_stake = len(marked_rows) * 100
            return_rate = 0.0 if total_stake == 0 else round(total_payout / total_stake, 4)
            result_summary = self._build_race_result_summary(top_pick=top_pick, return_rate=return_rate)
            validation_comment = self._build_race_validation_comment(marked_rows)

            payloads.append(
                (
                    validation_run_id,
                    race_id,
                    prediction_run_id,
                    agent_id,
                    None if top_pick is None else top_pick["horse_id"],
                    None if top_pick is None else top_pick["finish_position"],
                    int(top_pick is not None and top_pick["finish_position"] == 1),
                    int(
                        top_pick is not None
                        and top_pick["finish_position"] is not None
                        and top_pick["finish_position"] <= 3
                    ),
                    marks_hit_summary,
                    total_stake,
                    total_payout,
                    return_rate,
                    result_summary,
                    validation_comment,
                    validation_version,
                    created_at,
                )
            )
        return payloads

    def _build_horse_payloads(
        self,
        *,
        rows: list[dict[str, Any]],
        validation_run_id: str,
        prediction_run_id: str,
        agent_id: str,
        validation_version: str,
        created_at: str,
    ) -> list[tuple[Any, ...]]:
        return [
            (
                validation_run_id,
                row["race_id"],
                prediction_run_id,
                agent_id,
                row["horse_id"],
                row["mark"],
                row["predicted_rank"],
                row["finish_position"],
                row["popularity"],
                row["win_odds"],
                int(row["finish_position"] == 1) if row["finish_position"] is not None else 0,
                int(row["finish_position"] <= 3) if row["finish_position"] is not None else 0,
                self._classify_evaluation_result(
                    predicted_rank=row["predicted_rank"],
                    finish_position=row["finish_position"],
                ),
                validation_version,
                created_at,
            )
            for row in rows
        ]

    def _bucket_summary(
        self,
        rows: list[dict[str, Any]],
        payout_map: dict[tuple[str, str, str], int],
        predicate,
    ) -> dict[str, Any]:
        selected = [row for row in rows if predicate(row)]
        wins = sum(1 for row in selected if row["finish_position"] == 1)
        places = sum(
            1
            for row in selected
            if row["finish_position"] is not None and row["finish_position"] <= 3
        )
        win_return = 0
        place_return = 0
        for row in selected:
            horse_key = f"{int(row['horse_no']):02d}"
            race_id = str(row["race_id"])
            win_return += payout_map.get((race_id, "WIN", horse_key), 0)
            place_return += payout_map.get((race_id, "PLACE", horse_key), 0)
        return {
            "selections": len(selected),
            "win_rate": ratio(wins, len(selected)),
            "place_rate": ratio(places, len(selected)),
            "win_roi": roi(win_return, len(selected)),
            "place_roi": roi(place_return, len(selected)),
        }

    @staticmethod
    def _avg_finish_by_rank(rows: list[dict[str, Any]], key: str, max_rank: int = 10) -> list[dict[str, Any]]:
        grouped: dict[int, list[int]] = defaultdict(list)
        for row in rows:
            rank = row[key]
            finish = row["finish_position"]
            if rank is None or finish is None or int(rank) > max_rank:
                continue
            grouped[int(rank)].append(int(finish))
        return [
            {
                key: rank,
                "avg_finish_position": round(sum(values) / len(values), 3),
                "count": len(values),
            }
            for rank, values in sorted(grouped.items())
        ]

    @staticmethod
    def _build_race_result_summary(top_pick: dict[str, Any] | None, return_rate: float) -> str:
        if top_pick is None:
            return "top_pick=none"
        return (
            f"top_pick_finish={top_pick['finish_position']}, "
            f"top_pick_mark={top_pick['mark']}, "
            f"return_rate={return_rate:.4f}"
        )

    @staticmethod
    def _build_race_validation_comment(marked_rows: list[dict[str, Any]]) -> str:
        top3_count = sum(
            1 for row in marked_rows if row["finish_position"] is not None and row["finish_position"] <= 3
        )
        return f"marked_top3_count={top3_count}, marked_count={len(marked_rows)}"

    @staticmethod
    def _classify_evaluation_result(predicted_rank: int | None, finish_position: int | None) -> str:
        if predicted_rank is None or finish_position is None:
            return "neutral"
        if predicted_rank <= 3 and finish_position <= 3:
            return "correct"
        if predicted_rank <= 3 and finish_position > 3:
            return "missed"
        if predicted_rank > 3 and finish_position <= 3:
            return "undervalued"
        if predicted_rank == 1 and finish_position >= 8:
            return "overvalued"
        return "neutral"


def parse_metadata_json(value: object) -> dict[str, Any]:
    if not isinstance(value, str) or not value:
        return {}
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def int_or_none(*values: object) -> int | None:
    for value in values:
        if value is None:
            continue
        try:
            return int(value)
        except (TypeError, ValueError):
            continue
    return None


def float_or_none(*values: object) -> float | None:
    for value in values:
        if value is None:
            continue
        try:
            return float(value)
        except (TypeError, ValueError):
            continue
    return None


def ratio(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round(numerator / denominator, 4)


def roi(total_return: int, selections: int) -> float:
    if selections == 0:
        return 0.0
    return round(total_return / (selections * 100), 4)


def build_validation_run_id(prediction_run_id: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"validation_v0_1_0_{prediction_run_id}_{stamp}"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()
