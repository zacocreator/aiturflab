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


AGENT_ID = "condition_agent_v0"
AGENT_NAME = "Condition Agent v0"
PREDICTION_VERSION = "condition_score_v0.1.0"


@dataclass(frozen=True)
class ConditionRunnerInput:
    race_id: str
    race_date: str
    course_name: str
    race_no: int
    race_name: str
    horse_id: str
    horse_name: str | None
    horse_no: int
    distance_fit_score: float | None
    course_fit_score: float | None
    surface_fit_score: float | None
    going_fit_score: float | None
    rotation_fit_score: float | None
    same_condition_runs: int
    similar_condition_runs: int
    same_condition_place_rate: float | None
    condition_feature_confidence: float
    finish_position: int | None


@dataclass
class ConditionRunnerScore:
    race_id: str
    race_date: str
    course_name: str
    race_no: int
    race_name: str
    horse_id: str
    horse_name: str | None
    horse_no: int
    distance_fit_score: float | None
    course_fit_score: float | None
    surface_fit_score: float | None
    going_fit_score: float | None
    rotation_fit_score: float | None
    same_condition_runs: int
    similar_condition_runs: int
    same_condition_place_rate: float | None
    condition_feature_confidence: float
    finish_position: int | None
    raw_score: float | None
    normalized_score: float | None
    rank: int | None


class ConditionAgentV0:
    _RACE_ID_BATCH_SIZE = 900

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
                    "condition",
                    "Condition-fit scoring agent based on pre-race suitability.",
                    1,
                    3,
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
        rows = self._load_target_rows(feature_version, start_date, end_date, race_ids or [])
        races = self._build_race_scores(rows)
        payout_map = self._load_payout_map(races.keys())
        flattened = [runner for race_runners in races.values() for runner in race_runners]
        ranked = [runner for runner in flattened if runner.rank is not None]
        unknown = [runner for runner in flattened if runner.rank is None]

        sample_races = []
        for race_id in sorted(races.keys())[:5]:
            race_runners = sorted(races[race_id], key=lambda row: (row.rank if row.rank is not None else 999, row.horse_no))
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
                            "confidence": runner.condition_feature_confidence,
                            "distance_fit_score": runner.distance_fit_score,
                            "course_fit_score": runner.course_fit_score,
                            "surface_fit_score": runner.surface_fit_score,
                            "going_fit_score": runner.going_fit_score,
                            "rotation_fit_score": runner.rotation_fit_score,
                            "same_condition_runs": runner.same_condition_runs,
                            "similar_condition_runs": runner.similar_condition_runs,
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
            "filter": {"start_date": start_date, "end_date": end_date, "race_ids": race_ids or []},
            "target_race_count": len(races),
            "output_runner_count": len(flattened),
            "scored_runner_count": len(ranked),
            "unknown_count": len(unknown),
            "unknown_rate": ratio(len(unknown), len(flattened)),
            "raw_score_distribution": build_score_distribution([runner.raw_score for runner in ranked]),
            "normalized_score_distribution": build_score_distribution([runner.normalized_score for runner in ranked]),
            "confidence_distribution": build_distribution([round(r.condition_feature_confidence, 1) for r in flattened]),
            "condition_rank_1": self._build_roi_summary([r for r in ranked if r.rank == 1], payout_map),
            "condition_rank_top3": self._build_roi_summary([r for r in ranked if r.rank is not None and r.rank <= 3], payout_map),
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
        preview = self.run_preview(feature_version, start_date, end_date, race_ids)
        prediction_run_id = prediction_run_id or build_prediction_run_id(start_date, end_date, race_ids or [])
        now = utc_now()
        rows = self._load_target_rows(feature_version, start_date, end_date, race_ids or [])
        races = self._build_race_scores(rows)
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
                runner.condition_feature_confidence,
                PREDICTION_VERSION,
                feature_version,
                now,
                now,
            )
            for runner in flattened
        ]
        prediction_payloads = []
        for runner in flattened:
            mark = build_condition_mark(runner)
            prediction_payloads.append(
                (
                    prediction_run_id,
                    runner.race_id,
                    runner.horse_id,
                    AGENT_ID,
                    mark,
                    runner.rank,
                    build_condition_evaluation_summary(runner),
                    json.dumps(build_condition_metadata(runner), ensure_ascii=False, separators=(",", ":")),
                    json.dumps(build_condition_positive_reasons(runner), ensure_ascii=False),
                    json.dumps(build_condition_negative_reasons(runner), ensure_ascii=False),
                    1 if mark in {"\u25ce", "\u25cb", "\u25b2"} else 0,
                    1 if mark == "\u2606" else 0,
                    0,
                    runner.condition_feature_confidence,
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
                [prediction_run_id, race_id_value, PREDICTION_VERSION, feature_version, "manual_condition_score", "running", now, None, None, now, now],
            )
            connection.execute("DELETE FROM agent_scores WHERE prediction_run_id = ? AND agent_id = ?", [prediction_run_id, AGENT_ID])
            connection.execute("DELETE FROM agent_predictions WHERE prediction_run_id = ? AND agent_id = ?", [prediction_run_id, AGENT_ID])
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
                "UPDATE prediction_runs SET status = ?, finished_at = ?, updated_at = ? WHERE prediction_run_id = ?",
                ["succeeded", now, now, prediction_run_id],
            )
            connection.commit()
        preview["prediction_run_id"] = prediction_run_id
        return preview

    def _load_target_rows(self, feature_version: str, start_date: str | None, end_date: str | None, race_ids: list[str]) -> list[ConditionRunnerInput]:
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
              f.distance_fit_score,
              f.course_fit_score,
              f.surface_fit_score,
              f.going_fit_score,
              f.rotation_fit_score,
              f.same_condition_runs,
              f.similar_condition_runs,
              f.same_condition_place_rate,
              f.condition_feature_confidence,
              rs.finish_position
            FROM runner_feature_condition f
            INNER JOIN races r ON r.race_id = f.race_id
            INNER JOIN entries e ON e.race_id = f.race_id AND e.horse_id = f.horse_id
            LEFT JOIN results rs ON rs.race_id = f.race_id AND rs.horse_id = f.horse_id
            LEFT JOIN horses h ON h.horse_id = f.horse_id
            WHERE {" AND ".join(where_clauses)}
            ORDER BY r.date, f.race_id, e.horse_no
        """
        with sqlite_connection(self._db_path) as connection:
            rows = connection.execute(sql, params).fetchall()
        return [
            ConditionRunnerInput(
                race_id=row["race_id"],
                race_date=row["race_date"],
                course_name=row["course_name"],
                race_no=int(row["race_no"]),
                race_name=row["race_name"],
                horse_id=row["horse_id"],
                horse_name=row["horse_name"],
                horse_no=int(row["horse_no"]),
                distance_fit_score=to_float(row["distance_fit_score"]),
                course_fit_score=to_float(row["course_fit_score"]),
                surface_fit_score=to_float(row["surface_fit_score"]),
                going_fit_score=to_float(row["going_fit_score"]),
                rotation_fit_score=to_float(row["rotation_fit_score"]),
                same_condition_runs=int(row["same_condition_runs"]),
                similar_condition_runs=int(row["similar_condition_runs"]),
                same_condition_place_rate=to_float(row["same_condition_place_rate"]),
                condition_feature_confidence=float(row["condition_feature_confidence"]),
                finish_position=to_int(row["finish_position"]),
            )
            for row in rows
        ]

    def _build_race_scores(self, rows: list[ConditionRunnerInput]) -> dict[str, list[ConditionRunnerScore]]:
        race_map: dict[str, list[ConditionRunnerInput]] = {}
        for row in rows:
            race_map.setdefault(row.race_id, []).append(row)
        result: dict[str, list[ConditionRunnerScore]] = {}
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

    def _build_score_row(self, row: ConditionRunnerInput) -> ConditionRunnerScore:
        raw_score = compute_condition_score(row)
        return ConditionRunnerScore(
            race_id=row.race_id,
            race_date=row.race_date,
            course_name=row.course_name,
            race_no=row.race_no,
            race_name=row.race_name,
            horse_id=row.horse_id,
            horse_name=row.horse_name,
            horse_no=row.horse_no,
            distance_fit_score=row.distance_fit_score,
            course_fit_score=row.course_fit_score,
            surface_fit_score=row.surface_fit_score,
            going_fit_score=row.going_fit_score,
            rotation_fit_score=row.rotation_fit_score,
            same_condition_runs=row.same_condition_runs,
            similar_condition_runs=row.similar_condition_runs,
            same_condition_place_rate=row.same_condition_place_rate,
            condition_feature_confidence=row.condition_feature_confidence,
            finish_position=row.finish_position,
            raw_score=raw_score,
            normalized_score=None,
            rank=None,
        )

    def _load_payout_map(self, race_ids: Any) -> dict[tuple[str, str, str], int]:
        race_id_list = list(race_ids)
        if not race_id_list:
            return {}
        result: dict[tuple[str, str, str], int] = {}
        with sqlite_connection(self._db_path) as connection:
            for start_index in range(0, len(race_id_list), self._RACE_ID_BATCH_SIZE):
                batch = race_id_list[start_index : start_index + self._RACE_ID_BATCH_SIZE]
                placeholders = ",".join(["?"] * len(batch))
                sql = (
                    f"SELECT race_id, bet_type, selection_key, payout "
                    f"FROM payouts WHERE race_id IN ({placeholders}) AND bet_type IN ('WIN', 'PLACE')"
                )
                rows = connection.execute(sql, batch).fetchall()
                for row in rows:
                    result[(row["race_id"], row["bet_type"], row["selection_key"])] = int(row["payout"])
        return result

    def _build_roi_summary(self, runners: list[ConditionRunnerScore], payout_map: dict[tuple[str, str, str], int]) -> dict[str, Any]:
        win_return = 0
        place_return = 0
        for runner in runners:
            horse_key = f"{runner.horse_no:02d}"
            win_return += payout_map.get((runner.race_id, "WIN", horse_key), 0)
            place_return += payout_map.get((runner.race_id, "PLACE", horse_key), 0)
        return {
            "selections": len(runners),
            "win_rate": ratio(sum(1 for row in runners if row.finish_position == 1), len(runners)),
            "place_rate": ratio(sum(1 for row in runners if row.finish_position is not None and row.finish_position <= 3), len(runners)),
            "win_roi": roi(win_return, len(runners)),
            "place_roi": roi(place_return, len(runners)),
        }


def compute_condition_score(row: ConditionRunnerInput) -> float | None:
    if row.condition_feature_confidence <= 0.0:
        return None
    components = [row.distance_fit_score, row.course_fit_score, row.surface_fit_score, row.going_fit_score, row.rotation_fit_score]
    if all(value is None for value in components):
        return None
    distance = row.distance_fit_score if row.distance_fit_score is not None else 50.0
    course = row.course_fit_score if row.course_fit_score is not None else 50.0
    surface = row.surface_fit_score if row.surface_fit_score is not None else 50.0
    going = row.going_fit_score if row.going_fit_score is not None else 50.0
    rotation = row.rotation_fit_score if row.rotation_fit_score is not None else 50.0
    weighted = distance * 0.30 + course * 0.20 + surface * 0.25 + going * 0.10 + rotation * 0.15
    confidence_boost = 0.85 + (row.condition_feature_confidence * 0.15)
    return round(clamp(weighted * confidence_boost, 10.0, 95.0), 3)


def build_condition_mark(row: ConditionRunnerScore) -> str | None:
    star = (
        row.rank is not None
        and row.rank <= 8
        and row.condition_feature_confidence >= 0.6
        and (row.distance_fit_score or 0.0) >= 70.0
        and (row.surface_fit_score or 0.0) >= 70.0
    )
    return build_rank_mark(row.rank, row.condition_feature_confidence, star=star)


def build_condition_evaluation_summary(row: ConditionRunnerScore) -> str:
    if row.rank is None:
        return "Condition signal is unavailable for this runner."
    return (
        f"condition_rank={row.rank}, score={format_optional_float(row.raw_score)}, "
        f"same_condition_runs={row.same_condition_runs}, similar_condition_runs={row.similar_condition_runs}."
    )


def build_condition_positive_reasons(row: ConditionRunnerScore) -> list[str]:
    reasons: list[str] = []
    if row.distance_fit_score is not None and row.distance_fit_score >= 65.0:
        reasons.append(f"distance_fit_score={row.distance_fit_score:.1f}")
    if row.surface_fit_score is not None and row.surface_fit_score >= 65.0:
        reasons.append(f"surface_fit_score={row.surface_fit_score:.1f}")
    if row.course_fit_score is not None and row.course_fit_score >= 65.0:
        reasons.append(f"course_fit_score={row.course_fit_score:.1f}")
    if row.going_fit_score is not None and row.going_fit_score >= 65.0:
        reasons.append(f"going_fit_score={row.going_fit_score:.1f}")
    if row.same_condition_runs >= 1:
        reasons.append(f"same_condition_runs={row.same_condition_runs}")
    elif row.similar_condition_runs >= 3:
        reasons.append(f"similar_condition_runs={row.similar_condition_runs}")
    return reasons


def build_condition_negative_reasons(row: ConditionRunnerScore) -> list[str]:
    reasons: list[str] = []
    if row.rank is None:
        reasons.append("condition_score_unknown")
    if row.condition_feature_confidence <= 0.2:
        reasons.append(f"weak_condition_signal={row.condition_feature_confidence:.1f}")
    if row.distance_fit_score is not None and row.distance_fit_score < 45.0:
        reasons.append(f"distance_fit_score={row.distance_fit_score:.1f}")
    if row.surface_fit_score is not None and row.surface_fit_score < 45.0:
        reasons.append(f"surface_fit_score={row.surface_fit_score:.1f}")
    return reasons


def build_condition_metadata(row: ConditionRunnerScore) -> dict[str, Any]:
    return build_common_metadata(
        raw_score=row.raw_score,
        normalized_score=row.normalized_score,
        rank=row.rank,
        feature_confidence=row.condition_feature_confidence,
        agent_score_key="condition_score",
        agent_rank_key="condition_rank",
        extra={
            "distance_fit_score": row.distance_fit_score,
            "course_fit_score": row.course_fit_score,
            "surface_fit_score": row.surface_fit_score,
            "going_fit_score": row.going_fit_score,
            "rotation_fit_score": row.rotation_fit_score,
            "same_condition_runs": row.same_condition_runs,
            "similar_condition_runs": row.similar_condition_runs,
            "same_condition_place_rate": row.same_condition_place_rate,
            "condition_feature_confidence": row.condition_feature_confidence,
        },
    )


def build_normalized_score_map(runners: list[ConditionRunnerScore]) -> dict[str, float]:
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
    return [{"value": key, "count": counts[key]} for key in sorted(counts, key=lambda item: (str(type(item)), item))]


def build_score_distribution(values: list[float | None]) -> dict[str, float | None]:
    numeric_values = [float(value) for value in values if value is not None]
    if not numeric_values:
        return {"min": None, "max": None, "avg": None}
    return {"min": round(min(numeric_values), 4), "max": round(max(numeric_values), 4), "avg": round(sum(numeric_values) / len(numeric_values), 4)}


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


def build_prediction_run_id(start_date: str | None, end_date: str | None, race_ids: list[str]) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    if race_ids:
        scope = f"race_{race_ids[0]}" if len(race_ids) == 1 else f"races_{len(race_ids)}"
    else:
        from_part = (start_date or "unknown").replace("-", "")
        to_part = (end_date or "unknown").replace("-", "")
        scope = f"{from_part}_{to_part}"
    return f"condition_score_v0_1_0_{scope}_{stamp}"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()
