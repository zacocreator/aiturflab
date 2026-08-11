from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from src.common.sqlite_connection import sqlite_connection


@dataclass(frozen=True)
class TargetPaceRunner:
    race_id: str
    horse_id: str
    race_date: str
    course_name: str
    surface: str
    distance: int
    race_no: int
    race_name: str | None
    horse_no: int
    horse_name: str | None


@dataclass(frozen=True)
class PacePastRun:
    race_id: str
    horse_id: str
    race_date: str
    course_name: str
    surface: str
    distance: int
    finish_position: int | None
    corner_order: str | None
    first3f: float | None
    last3f: float | None


@dataclass(frozen=True)
class SavedPaceFeature:
    race_id: str
    horse_id: str
    horse_name: str | None
    horse_no: int | None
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
    feature_version: str


class PaceRepository:
    _HORSE_ID_BATCH_SIZE = 900

    def __init__(self, db_path: str | Path | None = None) -> None:
        self._db_path = db_path

    def list_target_runners_by_race_ids(self, race_ids: list[str]) -> list[TargetPaceRunner]:
        if not race_ids:
            return []
        placeholders = ",".join(["?"] * len(race_ids))
        sql = f"""
            SELECT
              e.race_id,
              e.horse_id,
              r.date AS race_date,
              r.course_name,
              r.surface,
              r.distance,
              r.race_no,
              r.race_name,
              e.horse_no,
              h.horse_name
            FROM entries e
            INNER JOIN races r
              ON r.race_id = e.race_id
            LEFT JOIN horses h
              ON h.horse_id = e.horse_id
            WHERE e.race_id IN ({placeholders})
            ORDER BY r.date, e.race_id, e.horse_no
        """
        with sqlite_connection(self._db_path) as connection:
            rows = connection.execute(sql, race_ids).fetchall()
        return [
            TargetPaceRunner(
                race_id=row["race_id"],
                horse_id=row["horse_id"],
                race_date=row["race_date"],
                course_name=row["course_name"],
                surface=row["surface"],
                distance=int(row["distance"]),
                race_no=int(row["race_no"]),
                race_name=row["race_name"],
                horse_no=int(row["horse_no"]),
                horse_name=row["horse_name"],
            )
            for row in rows
        ]

    def load_past_runs_for_horses(self, horse_ids: list[str], end_date: str) -> dict[str, list[PacePastRun]]:
        if not horse_ids:
            return {}

        result: dict[str, list[PacePastRun]] = {}
        for start_index in range(0, len(horse_ids), self._HORSE_ID_BATCH_SIZE):
            batch = horse_ids[start_index : start_index + self._HORSE_ID_BATCH_SIZE]
            placeholders = ",".join(["?"] * len(batch))
            sql = f"""
                SELECT
                  rs.race_id,
                  rs.horse_id,
                  r.date AS race_date,
                  r.course_name,
                  r.surface,
                  r.distance,
                  rs.finish_position,
                  rs.corner_order,
                  rpm.first3f,
                  rpm.last3f
                FROM results rs
                INNER JOIN races r
                  ON r.race_id = rs.race_id
                LEFT JOIN race_pace_metrics rpm
                  ON rpm.race_id = rs.race_id
                WHERE rs.horse_id IN ({placeholders})
                  AND r.date < ?
                ORDER BY rs.horse_id, r.date, rs.race_id
            """
            with sqlite_connection(self._db_path) as connection:
                rows = connection.execute(sql, [*batch, end_date]).fetchall()
            for row in rows:
                result.setdefault(row["horse_id"], []).append(
                    PacePastRun(
                        race_id=row["race_id"],
                        horse_id=row["horse_id"],
                        race_date=row["race_date"],
                        course_name=row["course_name"],
                        surface=row["surface"],
                        distance=int(row["distance"]),
                        finish_position=to_int(row["finish_position"]),
                        corner_order=row["corner_order"],
                        first3f=to_float(row["first3f"]),
                        last3f=to_float(row["last3f"]),
                    )
                )
        return result

    def list_saved_features_by_race(self, race_id: str, feature_version: str) -> list[SavedPaceFeature]:
        with sqlite_connection(self._db_path) as connection:
            exists = connection.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'runner_feature_pace'"
            ).fetchone()[0]
            if not exists:
                return []
            rows = connection.execute(
                """
                SELECT
                  f.race_id,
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
                  f.feature_version
                FROM runner_feature_pace f
                LEFT JOIN entries e
                  ON e.race_id = f.race_id
                 AND e.horse_id = f.horse_id
                LEFT JOIN horses h
                  ON h.horse_id = f.horse_id
                WHERE f.race_id = ?
                  AND f.feature_version = ?
                ORDER BY e.horse_no, f.horse_id
                """,
                [race_id, feature_version],
            ).fetchall()
        return [
            SavedPaceFeature(
                race_id=row["race_id"],
                horse_id=row["horse_id"],
                horse_name=row["horse_name"],
                horse_no=to_int(row["horse_no"]),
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
                feature_version=row["feature_version"],
            )
            for row in rows
        ]


def to_int(value: object) -> int | None:
    return None if value is None else int(value)


def to_float(value: object) -> float | None:
    return None if value is None else float(value)
