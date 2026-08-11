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
from src.common.sqlite_connection import sqlite_connection


AGENT_ID = "pace_agent_v0"
AGENT_NAME = "Pace Agent v0"
PREDICTION_VERSION = "pace_score_v0.1.2"
JRA_COURSE_NAMES = {
    "Sapporo",
    "Hakodate",
    "Fukushima",
    "Niigata",
    "Tokyo",
    "Nakayama",
    "Chukyo",
    "Kyoto",
    "Hanshin",
    "Kokura",
}


@dataclass(frozen=True)
class PaceRunnerInput:
    race_id: str
    race_date: str
    course_name: str
    race_no: int
    race_name: str | None
    horse_id: str
    horse_name: str | None
    horse_no: int
    recent_pace_delta: float | None
    recent_pace_delta_3r_mean: float | None
    recent_pace_delta_5r_mean: float | None
    pace_fit_fast_score: float | None
    pace_fit_slow_score: float | None
    preferred_pace_type: str | None
    expected_pace_type: str | None
    pace_match_score: float | None
    running_style_proxy: str | None
    front_pressure: float | None
    style_advantage_score: float | None
    valid_pace_run_count: int
    valid_style_run_count: int
    pace_feature_confidence: float
    finish_position: int | None


@dataclass
class PaceRunnerScore:
    race_id: str
    race_date: str
    course_name: str
    race_no: int
    race_name: str | None
    horse_id: str
    horse_name: str | None
    horse_no: int
    recent_pace_delta: float | None
    recent_pace_delta_3r_mean: float | None
    recent_pace_delta_5r_mean: float | None
    pace_fit_fast_score: float | None
    pace_fit_slow_score: float | None
    preferred_pace_type: str | None
    expected_pace_type: str | None
    pace_match_score: float | None
    running_style_proxy: str | None
    front_pressure: float | None
    style_advantage_score: float | None
    valid_pace_run_count: int
    valid_style_run_count: int
    pace_feature_confidence: float
    finish_position: int | None
    raw_score: float | None
    normalized_score: float | None
    rank: int | None


class PaceAgentV0:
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
                    "pace",
                    "Pace-fit scoring agent based on prior pace environment and style advantage.",
                    1,
                    5,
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
                            "confidence": runner.pace_feature_confidence,
                            "preferred_pace_type": runner.preferred_pace_type,
                            "expected_pace_type": runner.expected_pace_type,
                            "pace_match_score": runner.pace_match_score,
                            "running_style_proxy": runner.running_style_proxy,
                            "front_pressure": runner.front_pressure,
                            "style_advantage_score": runner.style_advantage_score,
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
            "confidence_distribution": build_distribution([round(r.pace_feature_confidence, 1) for r in flattened]),
            "pace_rank_1": self._build_roi_summary([r for r in ranked if r.rank == 1], payout_map),
            "pace_rank_top3": self._build_roi_summary([r for r in ranked if r.rank is not None and r.rank <= 3], payout_map),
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
                runner.pace_feature_confidence,
                PREDICTION_VERSION,
                feature_version,
                now,
                now,
            )
            for runner in flattened
        ]
        prediction_payloads = []
        for runner in flattened:
            mark = build_pace_mark(runner)
            prediction_payloads.append(
                (
                    prediction_run_id,
                    runner.race_id,
                    runner.horse_id,
                    AGENT_ID,
                    mark,
                    runner.rank,
                    build_pace_evaluation_summary(runner),
                    json.dumps(build_pace_metadata(runner), ensure_ascii=False, separators=(",", ":")),
                    json.dumps(build_pace_positive_reasons(runner), ensure_ascii=False),
                    json.dumps(build_pace_negative_reasons(runner), ensure_ascii=False),
                    1 if mark in {"\u25ce", "\u25cb", "\u25b2"} else 0,
                    1 if mark == "\u2606" else 0,
                    0,
                    runner.pace_feature_confidence,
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
                [prediction_run_id, race_id_value, PREDICTION_VERSION, feature_version, "manual_pace_score", "running", now, None, None, now, now],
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

    def _load_target_rows(self, feature_version: str, start_date: str | None, end_date: str | None, race_ids: list[str]) -> list[PaceRunnerInput]:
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
              f.recent_pace_delta,
              f.recent_pace_delta_3r_mean,
              f.recent_pace_delta_5r_mean,
              f.pace_fit_fast_score,
              f.pace_fit_slow_score,
              f.preferred_pace_type,
              f.expected_pace_type,
              f.pace_match_score,
              f.running_style_proxy,
              f.front_pressure,
              f.style_advantage_score,
              f.valid_pace_run_count,
              f.valid_style_run_count,
              f.pace_feature_confidence,
              rs.finish_position
            FROM runner_feature_pace f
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
            PaceRunnerInput(
                race_id=row["race_id"],
                race_date=row["race_date"],
                course_name=row["course_name"],
                race_no=int(row["race_no"]),
                race_name=row["race_name"],
                horse_id=row["horse_id"],
                horse_name=row["horse_name"],
                horse_no=int(row["horse_no"]),
                recent_pace_delta=to_float(row["recent_pace_delta"]),
                recent_pace_delta_3r_mean=to_float(row["recent_pace_delta_3r_mean"]),
                recent_pace_delta_5r_mean=to_float(row["recent_pace_delta_5r_mean"]),
                pace_fit_fast_score=to_float(row["pace_fit_fast_score"]),
                pace_fit_slow_score=to_float(row["pace_fit_slow_score"]),
                preferred_pace_type=row["preferred_pace_type"],
                expected_pace_type=row["expected_pace_type"],
                pace_match_score=to_float(row["pace_match_score"]),
                running_style_proxy=row["running_style_proxy"],
                front_pressure=to_float(row["front_pressure"]),
                style_advantage_score=to_float(row["style_advantage_score"]),
                valid_pace_run_count=int(row["valid_pace_run_count"]),
                valid_style_run_count=int(row["valid_style_run_count"]),
                pace_feature_confidence=float(row["pace_feature_confidence"]),
                finish_position=to_int(row["finish_position"]),
            )
            for row in rows
        ]

    def _build_race_scores(self, rows: list[PaceRunnerInput]) -> dict[str, list[PaceRunnerScore]]:
        race_map: dict[str, list[PaceRunnerInput]] = {}
        for row in rows:
            race_map.setdefault(row.race_id, []).append(row)
        result: dict[str, list[PaceRunnerScore]] = {}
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

    def _build_score_row(self, row: PaceRunnerInput) -> PaceRunnerScore:
        raw_score = compute_pace_score(row)
        return PaceRunnerScore(
            race_id=row.race_id,
            race_date=row.race_date,
            course_name=row.course_name,
            race_no=row.race_no,
            race_name=row.race_name,
            horse_id=row.horse_id,
            horse_name=row.horse_name,
            horse_no=row.horse_no,
            recent_pace_delta=row.recent_pace_delta,
            recent_pace_delta_3r_mean=row.recent_pace_delta_3r_mean,
            recent_pace_delta_5r_mean=row.recent_pace_delta_5r_mean,
            pace_fit_fast_score=row.pace_fit_fast_score,
            pace_fit_slow_score=row.pace_fit_slow_score,
            preferred_pace_type=row.preferred_pace_type,
            expected_pace_type=row.expected_pace_type,
            pace_match_score=row.pace_match_score,
            running_style_proxy=row.running_style_proxy,
            front_pressure=row.front_pressure,
            style_advantage_score=row.style_advantage_score,
            valid_pace_run_count=row.valid_pace_run_count,
            valid_style_run_count=row.valid_style_run_count,
            pace_feature_confidence=row.pace_feature_confidence,
            finish_position=row.finish_position,
            raw_score=raw_score,
            normalized_score=None,
            rank=None,
        )

    def _load_payout_map(self, race_ids: Any) -> dict[tuple[str, str, str], int]:
        race_id_list = list(race_ids)
        if not race_id_list:
            return {}
        payout_map: dict[tuple[str, str, str], int] = {}
        with sqlite_connection(self._db_path) as connection:
            for start in range(0, len(race_id_list), self._RACE_ID_BATCH_SIZE):
                batch = race_id_list[start : start + self._RACE_ID_BATCH_SIZE]
                placeholders = ",".join(["?"] * len(batch))
                rows = connection.execute(
                    f"""
                    SELECT race_id, bet_type, selection_key, payout
                    FROM payouts
                    WHERE race_id IN ({placeholders})
                      AND bet_type IN ('WIN', 'PLACE')
                    """,
                    batch,
                ).fetchall()
                for row in rows:
                    payout_map[(row["race_id"], row["bet_type"], row["selection_key"])] = int(row["payout"])
        return payout_map

    def _build_roi_summary(self, rows: list[PaceRunnerScore], payout_map: dict[tuple[str, str, str], int]) -> dict[str, Any]:
        win_return = 0
        place_return = 0
        for row in rows:
            horse_key = f"{int(row.horse_no):02d}"
            win_return += payout_map.get((row.race_id, "WIN", horse_key), 0)
            place_return += payout_map.get((row.race_id, "PLACE", horse_key), 0)
        return {
            "selections": len(rows),
            "win_rate": ratio(sum(1 for row in rows if row.finish_position == 1), len(rows)),
            "place_rate": ratio(sum(1 for row in rows if row.finish_position is not None and int(row.finish_position) <= 3), len(rows)),
            "win_roi": roi(win_return, len(rows)),
            "place_roi": roi(place_return, len(rows)),
        }


def compute_pace_score(row: PaceRunnerInput) -> float | None:
    if row.pace_feature_confidence <= 0.0:
        return None
    components = [
        row.pace_match_score,
        row.style_advantage_score,
        row.pace_fit_fast_score if row.expected_pace_type == "fast" else None,
        row.pace_fit_slow_score if row.expected_pace_type == "slow" else None,
        row.recent_pace_delta_3r_mean,
    ]
    if row.pace_match_score is None and row.style_advantage_score is None:
        return None
    pace_fit_component = 50.0
    if row.expected_pace_type == "fast" and row.pace_fit_fast_score is not None:
        pace_fit_component = row.pace_fit_fast_score
    elif row.expected_pace_type == "slow" and row.pace_fit_slow_score is not None:
        pace_fit_component = row.pace_fit_slow_score
    elif row.pace_fit_fast_score is not None and row.pace_fit_slow_score is not None:
        pace_fit_component = round((row.pace_fit_fast_score + row.pace_fit_slow_score) / 2, 3)
    recent_delta_component = normalize_recent_pace_delta(row.recent_pace_delta_3r_mean)
    base = (
        ((row.pace_match_score or 50.0) * 0.40)
        + ((row.style_advantage_score or 50.0) * 0.30)
        + (pace_fit_component * 0.20)
        + (recent_delta_component * 0.10)
    )
    confidence_scale = 0.85 + (row.pace_feature_confidence * 0.15)
    return round(clamp(base * confidence_scale, 10.0, 95.0), 3)


def build_pace_mark(row: PaceRunnerScore) -> str | None:
    if row.rank is None or row.pace_feature_confidence < 0.3:
        return None
    if row.rank == 1 and row.pace_feature_confidence >= 0.6:
        return "\u25ce"
    if row.rank == 2:
        return "\u25cb"
    if row.rank == 3:
        return "\u25b2"
    if row.rank in {4, 5}:
        return "\u25b3"
    if (
        row.rank <= 8
        and row.pace_feature_confidence >= 0.6
        and (row.pace_match_score or 0.0) >= 80.0
        and (row.style_advantage_score or 0.0) >= 75.0
    ):
        return "\u2606"
    return None


def build_pace_evaluation_summary(row: PaceRunnerScore) -> str:
    if row.rank is None:
        return "Pace signal is unavailable for this runner."
    return (
        f"pace_rank={row.rank}, score={format_optional_float(row.raw_score)}, "
        f"expected={row.expected_pace_type or 'unknown'}, preferred={row.preferred_pace_type or 'unknown'}."
    )


def build_pace_positive_reasons(row: PaceRunnerScore) -> list[str]:
    reasons: list[str] = []
    if row.pace_match_score is not None and row.pace_match_score >= 70.0:
        reasons.append(f"pace_match_score={row.pace_match_score:.1f}")
    if row.style_advantage_score is not None and row.style_advantage_score >= 65.0:
        reasons.append(f"style_advantage_score={row.style_advantage_score:.1f}")
    if row.expected_pace_type and row.preferred_pace_type and row.expected_pace_type == row.preferred_pace_type:
        reasons.append(f"expected_pace_matches_preference={row.expected_pace_type}")
    if row.valid_pace_run_count >= 3:
        reasons.append(f"valid_pace_run_count={row.valid_pace_run_count}")
    return reasons


def build_pace_negative_reasons(row: PaceRunnerScore) -> list[str]:
    reasons: list[str] = []
    if row.rank is None:
        reasons.append("pace_score_unknown")
    if row.pace_feature_confidence < 0.6:
        reasons.append(f"low_pace_feature_confidence={row.pace_feature_confidence:.1f}")
    if row.expected_pace_type and row.preferred_pace_type and row.expected_pace_type != row.preferred_pace_type:
        reasons.append(f"pace_mismatch={row.preferred_pace_type}_vs_{row.expected_pace_type}")
    if row.valid_style_run_count == 0:
        reasons.append("style_history_unavailable")
    return reasons


def build_pace_metadata(row: PaceRunnerScore) -> dict[str, Any]:
    return {
        "strength_score": row.raw_score,
        "strength_rank": row.rank,
        "normalized_score": row.normalized_score,
        "value_score": None,
        "value_rank": None,
        "feature_confidence": row.pace_feature_confidence,
        "pace_score": row.raw_score,
        "pace_rank": row.rank,
        "recent_pace_delta": row.recent_pace_delta,
        "recent_pace_delta_3r_mean": row.recent_pace_delta_3r_mean,
        "recent_pace_delta_5r_mean": row.recent_pace_delta_5r_mean,
        "pace_fit_fast_score": row.pace_fit_fast_score,
        "pace_fit_slow_score": row.pace_fit_slow_score,
        "preferred_pace_type": row.preferred_pace_type,
        "expected_pace_type": row.expected_pace_type,
        "pace_match_score": row.pace_match_score,
        "running_style_proxy": row.running_style_proxy,
        "front_pressure": row.front_pressure,
        "style_advantage_score": row.style_advantage_score,
        "valid_pace_run_count": row.valid_pace_run_count,
        "valid_style_run_count": row.valid_style_run_count,
        "pace_feature_confidence": row.pace_feature_confidence,
    }


def format_optional_float(value: float | None) -> str:
    if value is None:
        return "unknown"
    return f"{value:.1f}"


def normalize_recent_pace_delta(value: float | None) -> float:
    if value is None:
        return 50.0
    return round(clamp(50.0 + (value * 10.0), 20.0, 80.0), 3)


def build_normalized_score_map(rows: list[PaceRunnerScore]) -> dict[str, float]:
    raw_values = [float(row.raw_score) for row in rows if row.raw_score is not None]
    low = min(raw_values)
    high = max(raw_values)
    if high == low:
        return {row.horse_id: 50.0 for row in rows}
    return {
        row.horse_id: round(((float(row.raw_score) - low) / (high - low)) * 100.0, 3)
        for row in rows
        if row.raw_score is not None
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


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


def ratio(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round(numerator / denominator, 4)


def roi(total_return: int, selections: int) -> float:
    if selections == 0:
        return 0.0
    return round(total_return / (selections * 100), 4)


def build_prediction_run_id(start_date: str | None, end_date: str | None, race_ids: list[str]) -> str:
    if race_ids:
        suffix = race_ids[0] if len(race_ids) == 1 else f"{race_ids[0]}_{len(race_ids)}races"
    else:
        suffix = f"{(start_date or 'unknown').replace('-', '')}_{(end_date or 'unknown').replace('-', '')}"
    return f"pace_score_v0_1_2_{suffix}_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def to_int(value: object) -> int | None:
    return None if value is None else int(value)


def to_float(value: object) -> float | None:
    return None if value is None else float(value)
