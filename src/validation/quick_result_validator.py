from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.common.sqlite_connection import sqlite_connection
from src.validation.schema import ensure_quick_validation_schema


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
class QuickValidationSaveResult:
    quick_validation_run_id: str
    prediction_run_id: str
    quick_result_snapshot_id: str
    race_id: str
    top_pick_finish_position: int | None
    top_pick_win: int
    top_pick_place: int
    marked_horses_in_top3: int
    winner_mark: str | None


class QuickResultValidator:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self._db_path = db_path

    def save_quick_validation(
        self,
        *,
        prediction_run_id: str,
        race_id: str,
        agent_id: str = "index_agent_v0",
        quick_result_snapshot_id: str | None = None,
        validation_version: str = "quick_validation_v0.1.0",
        quick_validation_run_id: str | None = None,
    ) -> QuickValidationSaveResult:
        now = utc_now()
        quick_validation_run_id = quick_validation_run_id or build_quick_validation_run_id(
            prediction_run_id=prediction_run_id,
            race_id=race_id,
        )

        with sqlite_connection(self._db_path) as connection:
            ensure_quick_validation_schema(connection)
            snapshot = self._load_quick_result_snapshot(connection, race_id, quick_result_snapshot_id)
            if snapshot is None:
                raise ValueError(f"quick_result_snapshot not found for race_id={race_id}")

            predictions = self._load_predictions(connection, prediction_run_id, race_id, agent_id)
            if not predictions:
                raise ValueError(
                    f"agent_predictions not found for prediction_run_id={prediction_run_id}, race_id={race_id}, agent_id={agent_id}"
                )

            runners = self._load_quick_runners(connection, snapshot["quick_result_snapshot_id"], race_id)
            payouts = self._load_quick_payouts(connection, snapshot["quick_result_snapshot_id"], race_id)
            payload = self._build_result_payload(
                quick_validation_run_id=quick_validation_run_id,
                prediction_run_id=prediction_run_id,
                agent_id=agent_id,
                quick_result_snapshot_id=snapshot["quick_result_snapshot_id"],
                race_id=race_id,
                predictions=predictions,
                runners=runners,
                payouts=payouts,
                validation_version=validation_version,
                created_at=now,
            )

            connection.execute(
                """
                INSERT INTO quick_validation_runs (
                  quick_validation_run_id, prediction_run_id, agent_id, quick_result_snapshot_id,
                  race_id, validation_version, status, started_at, finished_at,
                  error_message, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(quick_validation_run_id) DO UPDATE SET
                  prediction_run_id=excluded.prediction_run_id,
                  agent_id=excluded.agent_id,
                  quick_result_snapshot_id=excluded.quick_result_snapshot_id,
                  race_id=excluded.race_id,
                  validation_version=excluded.validation_version,
                  status=excluded.status,
                  started_at=excluded.started_at,
                  finished_at=excluded.finished_at,
                  error_message=excluded.error_message,
                  updated_at=excluded.updated_at
                """,
                [
                    quick_validation_run_id,
                    prediction_run_id,
                    agent_id,
                    snapshot["quick_result_snapshot_id"],
                    race_id,
                    validation_version,
                    "running",
                    now,
                    None,
                    None,
                    now,
                    now,
                ],
            )
            connection.execute(
                "DELETE FROM quick_validation_results WHERE quick_validation_run_id = ?",
                [quick_validation_run_id],
            )
            connection.execute(
                """
                INSERT INTO quick_validation_results (
                  quick_validation_run_id, race_id, prediction_run_id, agent_id, quick_result_snapshot_id,
                  top_pick_horse_id, top_pick_finish_position, top_pick_win, top_pick_place,
                  marked_horses_in_top3, winner_mark, marks_hit_summary_json,
                  quick_review_summary, validation_version, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                payload,
            )
            connection.execute(
                """
                UPDATE quick_validation_runs
                   SET status = ?, finished_at = ?, updated_at = ?
                 WHERE quick_validation_run_id = ?
                """,
                ["succeeded", now, now, quick_validation_run_id],
            )
            connection.commit()

        summary = json.loads(payload[11])
        return QuickValidationSaveResult(
            quick_validation_run_id=quick_validation_run_id,
            prediction_run_id=prediction_run_id,
            quick_result_snapshot_id=snapshot["quick_result_snapshot_id"],
            race_id=race_id,
            top_pick_finish_position=payload[6],
            top_pick_win=payload[7],
            top_pick_place=payload[8],
            marked_horses_in_top3=payload[9],
            winner_mark=summary.get("winner_mark"),
        )

    @staticmethod
    def _load_quick_result_snapshot(connection: Any, race_id: str, snapshot_id: str | None) -> Any | None:
        if snapshot_id:
            return connection.execute(
                """
                SELECT *
                  FROM quick_result_snapshots
                 WHERE quick_result_snapshot_id = ?
                   AND race_id = ?
                """,
                [snapshot_id, race_id],
            ).fetchone()
        return connection.execute(
            """
            SELECT *
              FROM quick_result_snapshots
             WHERE race_id = ?
             ORDER BY captured_at DESC
             LIMIT 1
            """,
            [race_id],
        ).fetchone()

    @staticmethod
    def _load_predictions(connection: Any, prediction_run_id: str, race_id: str, agent_id: str) -> list[dict[str, Any]]:
        rows = connection.execute(
            """
            SELECT
              ap.prediction_run_id,
              ap.agent_id,
              ap.race_id,
              ap.horse_id,
              ap.mark,
              ap.predicted_rank,
              ap.metadata_json,
              ap.confidence,
              s.rank AS strength_rank,
              s.raw_score,
              s.normalized_score,
              COALESCE(e.horse_no, rc.horse_no) AS horse_no
            FROM agent_predictions ap
            LEFT JOIN agent_scores s
              ON s.prediction_run_id = ap.prediction_run_id
             AND s.agent_id = ap.agent_id
             AND s.race_id = ap.race_id
             AND s.horse_id = ap.horse_id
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
    def _load_quick_runners(connection: Any, snapshot_id: str, race_id: str) -> dict[str, dict[str, Any]]:
        rows = connection.execute(
            """
            SELECT *
              FROM quick_result_runners
             WHERE quick_result_snapshot_id = ?
               AND race_id = ?
            """,
            [snapshot_id, race_id],
        ).fetchall()
        return {row["horse_id"]: dict(row) for row in rows if row["horse_id"]}

    @staticmethod
    def _load_quick_payouts(connection: Any, snapshot_id: str, race_id: str) -> dict[tuple[str, str], int]:
        rows = connection.execute(
            """
            SELECT bet_type, selection_key, payout
              FROM quick_result_payouts
             WHERE quick_result_snapshot_id = ?
               AND race_id = ?
            """,
            [snapshot_id, race_id],
        ).fetchall()
        return {
            (row["bet_type"], row["selection_key"]): int(row["payout"])
            for row in rows
            if row["payout"] is not None
        }

    def _build_result_payload(
        self,
        *,
        quick_validation_run_id: str,
        prediction_run_id: str,
        agent_id: str,
        quick_result_snapshot_id: str,
        race_id: str,
        predictions: list[dict[str, Any]],
        runners: dict[str, dict[str, Any]],
        payouts: dict[tuple[str, str], int],
        validation_version: str,
        created_at: str,
    ) -> tuple[Any, ...]:
        ranked = sorted(
            predictions,
            key=lambda row: (
                int_or_default(row.get("predicted_rank"), 999),
                int_or_default(row.get("horse_no"), 999),
                str(row.get("horse_id") or ""),
            ),
        )
        top_pick = ranked[0] if ranked else None
        marked = [row for row in predictions if row.get("mark") in VISIBLE_MARKS]
        winner = next(
            (
                prediction
                for prediction in predictions
                if (runners.get(str(prediction["horse_id"])) or {}).get("finish_position") == 1
            ),
            None,
        )

        top_pick_result = None if top_pick is None else runners.get(str(top_pick["horse_id"]))
        top_pick_finish = None if top_pick_result is None else int_or_none(top_pick_result.get("finish_position"))
        top_pick_win = int(top_pick_finish == 1)
        top_pick_place = int(top_pick_finish is not None and top_pick_finish <= 3)
        marked_top3 = sum(
            1
            for row in marked
            if (finish := int_or_none((runners.get(str(row["horse_id"])) or {}).get("finish_position"))) is not None
            and finish <= 3
        )
        winner_mark = None if winner is None else winner.get("mark")

        marked_win_return = 0
        marked_place_return = 0
        for row in marked:
            runner = runners.get(str(row["horse_id"])) or {}
            horse_no = int_or_none(runner.get("horse_no"), row.get("horse_no"))
            if horse_no is None:
                continue
            key = f"{horse_no:02d}"
            marked_win_return += payouts.get(("WIN", key), 0)
            marked_place_return += payouts.get(("PLACE", key), 0)

        total_mark_stake = len(marked) * 100
        summary = {
            "top_pick_win": top_pick_win,
            "top_pick_place": top_pick_place,
            "marked_horses_in_top3": marked_top3,
            "winner_mark": winner_mark,
            "winner_mark_name": MARK_NAME_MAP.get(winner_mark),
            "winner_mark_unicode_escape": "" if winner_mark is None else winner_mark.encode("unicode_escape").decode(),
            "marked_count": len(marked),
            "marked_win_roi": roi(marked_win_return, len(marked)),
            "marked_place_roi": roi(marked_place_return, len(marked)),
            "matched_prediction_count": sum(1 for row in predictions if str(row["horse_id"]) in runners),
            "quick_result_runner_count": len(runners),
        }
        review = build_quick_review_summary(summary, top_pick_finish)

        return (
            quick_validation_run_id,
            race_id,
            prediction_run_id,
            agent_id,
            quick_result_snapshot_id,
            None if top_pick is None else top_pick["horse_id"],
            top_pick_finish,
            top_pick_win,
            top_pick_place,
            marked_top3,
            winner_mark,
            json.dumps(summary, ensure_ascii=False, sort_keys=True),
            review,
            validation_version,
            created_at,
        )


def build_quick_review_summary(summary: dict[str, Any], top_pick_finish: int | None) -> str:
    if top_pick_finish is None:
        if summary["marked_horses_in_top3"] > 0:
            return f"速報判定: 本命は着順なし。印内から{summary['marked_horses_in_top3']}頭が3着以内。"
        return "速報判定: 本命は着順なし。"
    if summary["top_pick_win"]:
        return "速報判定: 本命が1着。"
    if summary["top_pick_place"]:
        return f"速報判定: 本命は{top_pick_finish}着で馬券圏内。"
    if summary["marked_horses_in_top3"] > 0:
        return f"速報判定: 本命は届かず。印内から{summary['marked_horses_in_top3']}頭が3着以内。"
    return "速報判定: 印上位は馬券圏外。"


def int_or_none(*values: object) -> int | None:
    for value in values:
        if value is None:
            continue
        try:
            return int(value)
        except (TypeError, ValueError):
            continue
    return None


def int_or_default(value: object, default: int) -> int:
    parsed = int_or_none(value)
    return default if parsed is None else parsed


def roi(total_return: int, selections: int) -> float:
    if selections == 0:
        return 0.0
    return round(total_return / (selections * 100), 4)


def build_quick_validation_run_id(*, prediction_run_id: str, race_id: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"quick_validation_v0_1_0_{prediction_run_id}_{race_id}_{stamp}"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_quick_review_summary(summary: dict[str, Any], top_pick_finish: int | None) -> str:
    if top_pick_finish is None:
        if summary["marked_horses_in_top3"] > 0:
            return f"速報判定: 本命は着順なし。印内から{summary['marked_horses_in_top3']}頭が3着以内。"
        return "速報判定: 本命は着順なし。"
    if summary["top_pick_win"]:
        return "速報判定: 本命が1着。"
    if summary["top_pick_place"]:
        return f"速報判定: 本命は{top_pick_finish}着で3着以内。"
    if summary["marked_horses_in_top3"] > 0:
        return f"速報判定: 本命は届かず。印内から{summary['marked_horses_in_top3']}頭が3着以内。"
    return "速報判定: 本命・印馬とも届かず。"
