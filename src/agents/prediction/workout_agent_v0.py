from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.agents.prediction.schema import (
    AGENT_PREDICTIONS_DDL,
    AGENT_SCORES_DDL,
    PREDICTION_AGENTS_DDL,
    PREDICTION_INDEXES_DDL,
    PREDICTION_RUNS_DDL,
)
from src.agents.prediction.specialist_opinion import build_common_metadata, build_rank_mark, format_optional_float
from src.common.sqlite_connection import sqlite_connection


AGENT_ID = "workout_agent_v0"
AGENT_NAME = "Workout Agent v0"
PREDICTION_VERSION = "workout_score_v0.1.1"


@dataclass(frozen=True)
class WorkoutRunnerInput:
    race_id: str
    race_date: str
    course_name: str
    race_no: int
    race_name: str
    horse_id: str
    horse_name: str | None
    horse_no: int
    latest_workout_date: str | None
    days_since_latest_workout: int | None
    workout_count_7d: int
    workout_count_14d: int
    workout_count_30d: int
    latest_course_type: str | None
    latest_distance: int | None
    latest_time: float | None
    latest_last_3f: float | None
    latest_last_1f: float | None
    best_time_30d: float | None
    avg_time_30d: float | None
    workout_intensity_score: float | None
    workout_freshness_score: float | None
    workout_feature_confidence: float
    workout_comment: str | None
    finish_position: int | None


@dataclass
class WorkoutRunnerScore:
    race_id: str
    race_date: str
    course_name: str
    race_no: int
    race_name: str
    horse_id: str
    horse_name: str | None
    horse_no: int
    latest_workout_date: str | None
    days_since_latest_workout: int | None
    workout_count_7d: int
    workout_count_14d: int
    workout_count_30d: int
    latest_course_type: str | None
    latest_distance: int | None
    latest_time: float | None
    latest_last_3f: float | None
    latest_last_1f: float | None
    best_time_30d: float | None
    avg_time_30d: float | None
    workout_intensity_score: float | None
    workout_freshness_score: float | None
    workout_feature_confidence: float
    agent_confidence: float
    workout_comment: str | None
    finish_position: int | None
    raw_score: float | None
    normalized_score: float | None
    rank: int | None


class WorkoutAgentV0:
    def __init__(self, db_path: str | Path) -> None:
        self._db_path = db_path

    def ensure_prediction_schema(self) -> None:
        now = utc_now()
        with sqlite_connection(self._db_path) as connection:
            connection.execute(PREDICTION_RUNS_DDL)
            connection.execute(PREDICTION_AGENTS_DDL)
            connection.execute(AGENT_SCORES_DDL)
            connection.execute(AGENT_PREDICTIONS_DDL)
            self._ensure_agent_predictions_metadata_column(connection)
            for ddl in PREDICTION_INDEXES_DDL:
                connection.execute(ddl)
            connection.execute(
                """
                INSERT INTO prediction_agents (
                  agent_id, agent_name, agent_type, description, enabled, display_order, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(agent_id) DO UPDATE SET
                  agent_name=excluded.agent_name,
                  agent_type=excluded.agent_type,
                  description=excluded.description,
                  enabled=excluded.enabled,
                  display_order=excluded.display_order,
                  updated_at=excluded.updated_at
                """,
                [
                    AGENT_ID,
                    AGENT_NAME,
                    "workout",
                    "Supplemental workout-condition scoring agent.",
                    1,
                    2,
                    now,
                    now,
                ],
            )
            connection.commit()

    @staticmethod
    def _ensure_agent_predictions_metadata_column(connection: Any) -> None:
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(agent_predictions)").fetchall()}
        if "metadata_json" not in columns:
            connection.execute("ALTER TABLE agent_predictions ADD COLUMN metadata_json TEXT NULL")

    def run_preview(
        self,
        feature_version: str,
        start_date: str | None = None,
        end_date: str | None = None,
        race_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        target_rows = self._load_target_rows(
            feature_version=feature_version,
            start_date=start_date,
            end_date=end_date,
            race_ids=race_ids or [],
        )
        races = self._build_race_scores(target_rows)
        payout_map = self._load_payout_map(races.keys())
        flattened = [runner for race_runners in races.values() for runner in race_runners]
        ranked = [runner for runner in flattened if runner.rank is not None]
        unknown = [runner for runner in flattened if runner.rank is None]

        sample_races = []
        for race_id in sorted(races.keys())[:5]:
            race_runners = sorted(
                races[race_id],
                key=lambda row: (row.rank if row.rank is not None else 999, row.horse_no),
            )
            first = race_runners[0]
            sample_races.append(
                {
                    "race_id": race_id,
                    "date": first.race_date,
                    "course_name": first.course_name,
                    "race_no": first.race_no,
                    "race_name": first.race_name,
                    "runners": [
                        {
                            "horse_no": runner.horse_no,
                            "horse_name": runner.horse_name,
                            "raw_score": runner.raw_score,
                            "normalized_score": runner.normalized_score,
                            "rank": runner.rank,
                            "confidence": runner.agent_confidence,
                            "feature_confidence": runner.workout_feature_confidence,
                            "course_type": runner.latest_course_type,
                            "distance_f": runner.latest_distance,
                            "workout_count_14d": runner.workout_count_14d,
                            "workout_count_30d": runner.workout_count_30d,
                            "days_since_latest_workout": runner.days_since_latest_workout,
                            "comment": runner.workout_comment,
                            "finish_position": runner.finish_position,
                        }
                        for runner in race_runners[:5]
                    ],
                }
            )

        return {
            "db_path": str(self._db_path),
            "prediction_version": PREDICTION_VERSION,
            "feature_version": feature_version,
            "filter": {
                "start_date": start_date,
                "end_date": end_date,
                "race_ids": race_ids or [],
            },
            "target_race_count": len(races),
            "output_runner_count": len(flattened),
            "scored_runner_count": len(ranked),
            "unknown_count": len(unknown),
            "unknown_rate": ratio(len(unknown), len(flattened)),
            "raw_score_distribution": build_score_distribution([runner.raw_score for runner in ranked]),
            "normalized_score_distribution": build_score_distribution(
                [runner.normalized_score for runner in ranked]
            ),
            "confidence_distribution": build_distribution(
                [round(runner.agent_confidence, 1) for runner in flattened]
            ),
            "course_type_counts": build_distribution(
                [runner.latest_course_type or "UNKNOWN" for runner in flattened]
            ),
            "workout_rank_1": self._build_roi_summary(
                [runner for runner in ranked if runner.rank == 1],
                payout_map,
            ),
            "workout_rank_top3": self._build_roi_summary(
                [runner for runner in ranked if runner.rank is not None and runner.rank <= 3],
                payout_map,
            ),
            "sample_races": sample_races,
        }

    def run_and_save(
        self,
        feature_version: str,
        start_date: str | None = None,
        end_date: str | None = None,
        race_ids: list[str] | None = None,
        prediction_run_id: str | None = None,
    ) -> dict[str, Any]:
        self.ensure_prediction_schema()
        preview = self.run_preview(
            feature_version=feature_version,
            start_date=start_date,
            end_date=end_date,
            race_ids=race_ids,
        )
        prediction_run_id = prediction_run_id or build_prediction_run_id(
            start_date=start_date,
            end_date=end_date,
            race_ids=race_ids or [],
        )
        now = utc_now()
        target_rows = self._load_target_rows(
            feature_version=feature_version,
            start_date=start_date,
            end_date=end_date,
            race_ids=race_ids or [],
        )
        races = self._build_race_scores(target_rows)
        flattened = [runner for race_runners in races.values() for runner in race_runners]
        race_id_value = flattened[0].race_id if len({row.race_id for row in flattened}) == 1 else None

        payloads = [
            (
                prediction_run_id,
                runner.race_id,
                runner.horse_id,
                AGENT_ID,
                runner.raw_score,
                runner.normalized_score,
                runner.rank,
                runner.agent_confidence,
                PREDICTION_VERSION,
                feature_version,
                now,
                now,
            )
            for runner in flattened
        ]
        prediction_payloads = []
        for runner in flattened:
            mark = build_workout_mark(runner)
            prediction_payloads.append(
                (
                    prediction_run_id,
                    runner.race_id,
                    runner.horse_id,
                    AGENT_ID,
                    mark,
                    runner.rank,
                    build_workout_evaluation_summary(runner),
                    json.dumps(build_workout_metadata(runner), ensure_ascii=False, separators=(",", ":")),
                    json.dumps(build_workout_positive_reasons(runner), ensure_ascii=False),
                    json.dumps(build_workout_negative_reasons(runner), ensure_ascii=False),
                    1 if mark in {"\u25ce", "\u25cb", "\u25b2"} else 0,
                    1 if mark == "\u2606" else 0,
                    0,
                    runner.agent_confidence,
                    PREDICTION_VERSION,
                    feature_version,
                    now,
                    now,
                )
            )

        with sqlite_connection(self._db_path) as connection:
            connection.execute(
                """
                INSERT INTO prediction_runs (
                  prediction_run_id, race_id, prediction_version, feature_version, run_mode, status,
                  started_at, finished_at, error_message, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(prediction_run_id) DO UPDATE SET
                  race_id=excluded.race_id,
                  prediction_version=excluded.prediction_version,
                  feature_version=excluded.feature_version,
                  run_mode=excluded.run_mode,
                  status=excluded.status,
                  started_at=excluded.started_at,
                  finished_at=excluded.finished_at,
                  error_message=excluded.error_message,
                  updated_at=excluded.updated_at
                """,
                [
                    prediction_run_id,
                    race_id_value,
                    PREDICTION_VERSION,
                    feature_version,
                    "manual_workout_score",
                    "running",
                    now,
                    None,
                    None,
                    now,
                    now,
                ],
            )
            connection.execute(
                "DELETE FROM agent_scores WHERE prediction_run_id = ? AND agent_id = ?",
                [prediction_run_id, AGENT_ID],
            )
            connection.execute(
                "DELETE FROM agent_predictions WHERE prediction_run_id = ? AND agent_id = ?",
                [prediction_run_id, AGENT_ID],
            )
            connection.executemany(
                """
                INSERT INTO agent_scores (
                  prediction_run_id, race_id, horse_id, agent_id, raw_score, normalized_score, rank,
                  confidence, score_version, feature_version, generated_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                payloads,
            )
            connection.executemany(
                """
                INSERT INTO agent_predictions (
                  prediction_run_id, race_id, horse_id, agent_id, mark, predicted_rank, evaluation_summary,
                  metadata_json, positive_reasons, negative_reasons, recommended_flag, hidden_pick_flag,
                  eliminate_flag, confidence, prediction_version, feature_version, generated_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                prediction_payloads,
            )
            connection.execute(
                """
                UPDATE prediction_runs
                SET status = ?, finished_at = ?, updated_at = ?
                WHERE prediction_run_id = ?
                """,
                ["succeeded", now, now, prediction_run_id],
            )
            connection.commit()

        preview["prediction_run_id"] = prediction_run_id
        preview["saved"] = self._build_saved_summary(prediction_run_id=prediction_run_id)
        return preview

    def _load_target_rows(
        self,
        feature_version: str,
        start_date: str | None,
        end_date: str | None,
        race_ids: list[str],
    ) -> list[WorkoutRunnerInput]:
        where_clauses = ["f.feature_version = ?"]
        params: list[Any] = [feature_version]
        if race_ids:
            placeholders = ",".join(["?"] * len(race_ids))
            where_clauses.append(f"r.race_id IN ({placeholders})")
            params.extend(race_ids)
        else:
            if start_date is not None:
                where_clauses.append("r.date >= ?")
                params.append(start_date)
            if end_date is not None:
                where_clauses.append("r.date <= ?")
                params.append(end_date)

        sql = f"""
            SELECT
              f.race_id,
              r.date AS race_date,
              r.course_name,
              r.race_no,
              r.race_name,
              f.horse_id,
              h.horse_name,
              e.horse_no,
              f.latest_workout_date,
              f.days_since_latest_workout,
              f.workout_count_7d,
              f.workout_count_14d,
              f.workout_count_30d,
              f.latest_course_type,
              f.latest_distance,
              f.latest_time,
              f.latest_last_3f,
              f.latest_last_1f,
              f.best_time_30d,
              f.avg_time_30d,
              f.workout_intensity_score,
              f.workout_freshness_score,
              f.workout_feature_confidence,
              f.workout_comment,
              rs.finish_position
            FROM runner_feature_workout f
            INNER JOIN races r
              ON r.race_id = f.race_id
            INNER JOIN entries e
              ON e.race_id = f.race_id
             AND e.horse_id = f.horse_id
            LEFT JOIN results rs
              ON rs.race_id = f.race_id
             AND rs.horse_id = f.horse_id
            LEFT JOIN horses h
              ON h.horse_id = f.horse_id
            WHERE {" AND ".join(where_clauses)}
            ORDER BY r.date, f.race_id, e.horse_no
        """
        with sqlite_connection(self._db_path) as connection:
            rows = connection.execute(sql, params).fetchall()
        return [
            WorkoutRunnerInput(
                race_id=row["race_id"],
                race_date=row["race_date"],
                course_name=row["course_name"],
                race_no=int(row["race_no"]),
                race_name=row["race_name"],
                horse_id=row["horse_id"],
                horse_name=row["horse_name"],
                horse_no=int(row["horse_no"]),
                latest_workout_date=row["latest_workout_date"],
                days_since_latest_workout=to_int(row["days_since_latest_workout"]),
                workout_count_7d=int(row["workout_count_7d"]),
                workout_count_14d=int(row["workout_count_14d"]),
                workout_count_30d=int(row["workout_count_30d"]),
                latest_course_type=row["latest_course_type"],
                latest_distance=to_int(row["latest_distance"]),
                latest_time=to_float(row["latest_time"]),
                latest_last_3f=to_float(row["latest_last_3f"]),
                latest_last_1f=to_float(row["latest_last_1f"]),
                best_time_30d=to_float(row["best_time_30d"]),
                avg_time_30d=to_float(row["avg_time_30d"]),
                workout_intensity_score=to_float(row["workout_intensity_score"]),
                workout_freshness_score=to_float(row["workout_freshness_score"]),
                workout_feature_confidence=float(row["workout_feature_confidence"]),
                workout_comment=row["workout_comment"],
                finish_position=to_int(row["finish_position"]),
            )
            for row in rows
        ]

    def _build_race_scores(
        self,
        rows: list[WorkoutRunnerInput],
    ) -> dict[str, list[WorkoutRunnerScore]]:
        race_map: dict[str, list[WorkoutRunnerInput]] = {}
        for row in rows:
            race_map.setdefault(row.race_id, []).append(row)

        result: dict[str, list[WorkoutRunnerScore]] = {}
        for race_id, race_rows in race_map.items():
            runners = [self._build_score_row(row) for row in race_rows]
            scored = [runner for runner in runners if runner.raw_score is not None]
            if scored:
                scored_sorted = sorted(scored, key=lambda row: (-float(row.raw_score), row.horse_no))
                for rank, runner in enumerate(scored_sorted, start=1):
                    runner.rank = rank
                normalized_map = build_normalized_score_map(scored_sorted)
                for runner in scored_sorted:
                    runner.normalized_score = normalized_map[runner.horse_id]
            result[race_id] = sorted(runners, key=lambda row: row.horse_no)
        return result

    def _build_score_row(self, row: WorkoutRunnerInput) -> WorkoutRunnerScore:
        raw_score = compute_workout_score(row)
        agent_confidence = compute_agent_confidence(row)
        return WorkoutRunnerScore(
            race_id=row.race_id,
            race_date=row.race_date,
            course_name=row.course_name,
            race_no=row.race_no,
            race_name=row.race_name,
            horse_id=row.horse_id,
            horse_name=row.horse_name,
            horse_no=row.horse_no,
            latest_workout_date=row.latest_workout_date,
            days_since_latest_workout=row.days_since_latest_workout,
            workout_count_7d=row.workout_count_7d,
            workout_count_14d=row.workout_count_14d,
            workout_count_30d=row.workout_count_30d,
            latest_course_type=row.latest_course_type,
            latest_distance=row.latest_distance,
            latest_time=row.latest_time,
            latest_last_3f=row.latest_last_3f,
            latest_last_1f=row.latest_last_1f,
            best_time_30d=row.best_time_30d,
            avg_time_30d=row.avg_time_30d,
            workout_intensity_score=row.workout_intensity_score,
            workout_freshness_score=row.workout_freshness_score,
            workout_feature_confidence=row.workout_feature_confidence,
            agent_confidence=agent_confidence,
            workout_comment=row.workout_comment,
            finish_position=row.finish_position,
            raw_score=raw_score,
            normalized_score=None,
            rank=None,
        )

    def _load_payout_map(self, race_ids: Any) -> dict[tuple[str, str, str], int]:
        race_id_list = list(race_ids)
        if not race_id_list:
            return {}
        placeholders = ",".join(["?"] * len(race_id_list))
        sql = f"""
            SELECT race_id, bet_type, selection_key, payout
            FROM payouts
            WHERE race_id IN ({placeholders})
              AND bet_type IN ('WIN', 'PLACE')
        """
        with sqlite_connection(self._db_path) as connection:
            rows = connection.execute(sql, race_id_list).fetchall()
        return {
            (row["race_id"], row["bet_type"], row["selection_key"]): int(row["payout"])
            for row in rows
        }

    def _build_roi_summary(
        self,
        runners: list[WorkoutRunnerScore],
        payout_map: dict[tuple[str, str, str], int],
    ) -> dict[str, Any]:
        win_return = 0
        place_return = 0
        for runner in runners:
            horse_key = f"{runner.horse_no:02d}"
            win_return += payout_map.get((runner.race_id, "WIN", horse_key), 0)
            place_return += payout_map.get((runner.race_id, "PLACE", horse_key), 0)
        return {
            "selections": len(runners),
            "win_rate": ratio(sum(1 for row in runners if row.finish_position == 1), len(runners)),
            "place_rate": ratio(
                sum(1 for row in runners if row.finish_position is not None and row.finish_position <= 3),
                len(runners),
            ),
            "win_roi": roi(win_return, len(runners)),
            "place_roi": roi(place_return, len(runners)),
        }

    def _build_saved_summary(self, prediction_run_id: str) -> dict[str, Any]:
        with sqlite_connection(self._db_path) as connection:
            row = connection.execute(
                """
                SELECT
                  COUNT(*) AS row_count,
                  COUNT(DISTINCT race_id) AS race_count,
                  SUM(CASE WHEN raw_score IS NULL THEN 1 ELSE 0 END) AS unknown_count,
                  MIN(raw_score) AS raw_min,
                  MAX(raw_score) AS raw_max,
                  AVG(raw_score) AS raw_avg
                FROM agent_scores
                WHERE prediction_run_id = ?
                  AND agent_id = ?
                """,
                [prediction_run_id, AGENT_ID],
            ).fetchone()
        return {
            "agent_scores_count": int(row["row_count"] or 0),
            "race_count": int(row["race_count"] or 0),
            "unknown_count": int(row["unknown_count"] or 0),
            "raw_score_min": to_float(row["raw_min"]),
            "raw_score_max": to_float(row["raw_max"]),
            "raw_score_avg": round(float(row["raw_avg"]), 4) if row["raw_avg"] is not None else None,
        }


def compute_workout_score(row: WorkoutRunnerInput) -> float | None:
    if row.workout_feature_confidence <= 0.0 or row.workout_count_30d <= 0:
        return None
    if row.workout_freshness_score is None or row.workout_intensity_score is None:
        return None

    freshness_component = clamp(row.workout_freshness_score / 100.0, 0.0, 1.0)
    count_14d_component = min(1.0, row.workout_count_14d / 2.0)
    count_30d_component = min(1.0, row.workout_count_30d / 4.0)
    count_component = clamp((count_14d_component * 0.6) + (count_30d_component * 0.4), 0.0, 1.0)
    intensity_component = clamp(row.workout_intensity_score / 100.0, 0.0, 1.0)
    completeness_component = clamp(row.workout_feature_confidence / 0.9, 0.0, 1.0)

    weighted_score = 100.0 * (
        freshness_component * 0.35
        + count_component * 0.30
        + intensity_component * 0.20
        + completeness_component * 0.15
    )
    compressed_score = 10.0 + (weighted_score * 0.80)
    return round(clamp(compressed_score, 10.0, 90.0), 3)


def build_workout_mark(row: WorkoutRunnerScore) -> str | None:
    star = (
        row.rank is not None
        and row.rank <= 8
        and row.agent_confidence >= 0.7
        and row.workout_count_14d >= 2
        and (row.workout_freshness_score or 0.0) >= 70.0
    )
    return build_rank_mark(row.rank, row.agent_confidence, star=star)


def build_workout_evaluation_summary(row: WorkoutRunnerScore) -> str:
    if row.rank is None:
        return "Workout signal is unavailable for this runner."
    return (
        f"workout_rank={row.rank}, score={format_optional_float(row.raw_score)}, "
        f"latest={row.latest_course_type or 'unknown'}{row.latest_distance or '-'}F, "
        f"count_14d={row.workout_count_14d}."
    )


def build_workout_positive_reasons(row: WorkoutRunnerScore) -> list[str]:
    reasons: list[str] = []
    if row.workout_freshness_score is not None and row.workout_freshness_score >= 65.0:
        reasons.append(f"workout_freshness_score={row.workout_freshness_score:.1f}")
    if row.workout_intensity_score is not None and row.workout_intensity_score >= 65.0:
        reasons.append(f"workout_intensity_score={row.workout_intensity_score:.1f}")
    if row.workout_count_14d >= 2:
        reasons.append(f"workout_count_14d={row.workout_count_14d}")
    if row.workout_count_30d >= 4:
        reasons.append(f"workout_count_30d={row.workout_count_30d}")
    if row.latest_workout_date is not None:
        reasons.append(f"latest_workout_date={row.latest_workout_date}")
    return reasons


def build_workout_negative_reasons(row: WorkoutRunnerScore) -> list[str]:
    reasons: list[str] = []
    if row.rank is None:
        reasons.append("workout_score_unknown")
    if row.agent_confidence < 0.5:
        reasons.append(f"low_workout_agent_confidence={row.agent_confidence:.1f}")
    if row.days_since_latest_workout is not None and row.days_since_latest_workout > 14:
        reasons.append(f"days_since_latest_workout={row.days_since_latest_workout}")
    if row.workout_count_30d == 0:
        reasons.append("no_workout_30d")
    return reasons


def build_workout_metadata(row: WorkoutRunnerScore) -> dict[str, Any]:
    return build_common_metadata(
        raw_score=row.raw_score,
        normalized_score=row.normalized_score,
        rank=row.rank,
        feature_confidence=row.agent_confidence,
        agent_score_key="workout_score",
        agent_rank_key="workout_rank",
        extra={
            "latest_workout_date": row.latest_workout_date,
            "days_since_latest_workout": row.days_since_latest_workout,
            "workout_count_7d": row.workout_count_7d,
            "workout_count_14d": row.workout_count_14d,
            "workout_count_30d": row.workout_count_30d,
            "latest_course_type": row.latest_course_type,
            "latest_distance": row.latest_distance,
            "latest_time": row.latest_time,
            "latest_last_3f": row.latest_last_3f,
            "latest_last_1f": row.latest_last_1f,
            "best_time_30d": row.best_time_30d,
            "avg_time_30d": row.avg_time_30d,
            "workout_intensity_score": row.workout_intensity_score,
            "workout_freshness_score": row.workout_freshness_score,
            "workout_feature_confidence": row.workout_feature_confidence,
            "workout_agent_confidence": row.agent_confidence,
            "workout_comment": row.workout_comment,
        },
    )


def compute_agent_confidence(row: WorkoutRunnerInput) -> float:
    if row.workout_feature_confidence <= 0.0 or row.workout_count_30d <= 0:
        return 0.0

    latest_course_type = row.latest_course_type or "UNKNOWN"
    latest_distance = row.latest_distance or 0
    has_time_pair = row.latest_time is not None and row.latest_last_1f is not None

    if (
        row.workout_feature_confidence >= 0.9
        and row.workout_count_7d >= 2
        and row.workout_count_14d >= 3
        and has_time_pair
        and latest_course_type != "UNKNOWN"
        and latest_distance >= 6
    ):
        return 0.9
    if row.workout_feature_confidence >= 0.8 and row.workout_count_14d >= 2 and has_time_pair:
        return 0.8
    if row.workout_feature_confidence >= 0.7 and row.workout_count_30d >= 2:
        return 0.7
    if row.workout_feature_confidence >= 0.5:
        return 0.5
    return 0.3


def build_normalized_score_map(runners: list[WorkoutRunnerScore]) -> dict[str, float]:
    scores = [float(runner.raw_score) for runner in runners if runner.raw_score is not None]
    min_score = min(scores)
    max_score = max(scores)
    if max_score == min_score:
        return {runner.horse_id: 50.0 for runner in runners}
    return {
        runner.horse_id: round(((float(runner.raw_score) - min_score) / (max_score - min_score)) * 100.0, 3)
        for runner in runners
        if runner.raw_score is not None
    }


def build_distribution(values: list[Any]) -> list[dict[str, Any]]:
    counts: dict[Any, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return [
        {"value": key, "count": counts[key]}
        for key in sorted(counts, key=lambda item: (str(type(item)), item))
    ]


def build_score_distribution(values: list[float | None]) -> dict[str, float | None]:
    numeric_values = [float(value) for value in values if value is not None]
    if not numeric_values:
        return {"min": None, "max": None, "avg": None}
    return {
        "min": round(min(numeric_values), 4),
        "max": round(max(numeric_values), 4),
        "avg": round(sum(numeric_values) / len(numeric_values), 4),
    }


def clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def ratio(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round(numerator / denominator, 4)


def roi(total_return: int, selections: int) -> float:
    if selections == 0:
        return 0.0
    return round(total_return / (selections * 100), 4)


def to_float(value: Any) -> float | None:
    return None if value is None else float(value)


def to_int(value: Any) -> int | None:
    return None if value is None else int(value)


def build_prediction_run_id(
    start_date: str | None,
    end_date: str | None,
    race_ids: list[str],
) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    if race_ids:
        scope = f"race_{race_ids[0]}" if len(race_ids) == 1 else f"races_{len(race_ids)}"
    else:
        from_part = (start_date or "unknown").replace("-", "")
        to_part = (end_date or "unknown").replace("-", "")
        scope = f"{from_part}_{to_part}"
    return f"workout_score_v0_1_1_{scope}_{stamp}"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()
