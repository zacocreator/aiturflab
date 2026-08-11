from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from src.common.sqlite_connection import sqlite_connection


@dataclass(frozen=True)
class TargetRunner:
    race_id: str
    horse_id: str
    race_date: str


@dataclass(frozen=True)
class WorkoutRecord:
    training_type: str
    horse_id: str
    training_date: str
    training_time: str | None
    training_center: str | None
    course: str | None
    course_around: str | None
    total_10f: float | None
    total_9f: float | None
    total_8f: float | None
    total_7f: float | None
    total_6f: float | None
    total_5f: float | None
    total_4f: float | None
    total_3f: float | None
    total_2f: float | None
    lap_3f: float | None
    lap_2f: float | None
    lap_1f: float | None


@dataclass(frozen=True)
class SavedWorkoutFeature:
    race_id: str
    horse_id: str
    horse_name: str | None
    horse_no: int | None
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
    feature_version: str


class WorkoutRepository:
    _HORSE_ID_BATCH_SIZE = 900

    def __init__(self, db_path: str | Path | None = None) -> None:
        self._db_path = db_path

    def list_target_runners_by_race_ids(self, race_ids: list[str]) -> list[TargetRunner]:
        if not race_ids:
            return []

        placeholders = ",".join(["?"] * len(race_ids))
        sql = f"""
            SELECT
              e.race_id,
              e.horse_id,
              r.date AS race_date
            FROM entries e
            INNER JOIN races r
              ON r.race_id = e.race_id
            WHERE e.race_id IN ({placeholders})
            ORDER BY r.date, e.race_id, e.horse_no
        """
        with sqlite_connection(self._db_path) as connection:
            rows = connection.execute(sql, race_ids).fetchall()
        return [
            TargetRunner(
                race_id=row["race_id"],
                horse_id=row["horse_id"],
                race_date=row["race_date"],
            )
            for row in rows
        ]

    def load_workouts_for_horses(
        self,
        horse_ids: list[str],
        start_date: str,
        end_date: str,
    ) -> dict[str, list[WorkoutRecord]]:
        if not horse_ids:
            return {}

        result: dict[str, list[WorkoutRecord]] = {}
        for start_index in range(0, len(horse_ids), self._HORSE_ID_BATCH_SIZE):
            batch = horse_ids[start_index : start_index + self._HORSE_ID_BATCH_SIZE]
            placeholders = ",".join(["?"] * len(batch))
            sql = f"""
                SELECT
                  training_type,
                  horse_id,
                  training_date,
                  training_time,
                  training_center,
                  course,
                  course_around,
                  total_10f,
                  total_9f,
                  total_8f,
                  total_7f,
                  total_6f,
                  total_5f,
                  total_4f,
                  total_3f,
                  total_2f,
                  lap_3f,
                  lap_2f,
                  lap_1f
                FROM workouts
                WHERE horse_id IN ({placeholders})
                  AND training_date BETWEEN ? AND ?
                ORDER BY horse_id, training_date, training_time
            """
            with sqlite_connection(self._db_path) as connection:
                rows = connection.execute(sql, [*batch, start_date, end_date]).fetchall()
            for row in rows:
                result.setdefault(row["horse_id"], []).append(
                    WorkoutRecord(
                        training_type=row["training_type"],
                        horse_id=row["horse_id"],
                        training_date=row["training_date"],
                        training_time=row["training_time"],
                        training_center=row["training_center"],
                        course=row["course"],
                        course_around=row["course_around"],
                        total_10f=row["total_10f"],
                        total_9f=row["total_9f"],
                        total_8f=row["total_8f"],
                        total_7f=row["total_7f"],
                        total_6f=row["total_6f"],
                        total_5f=row["total_5f"],
                        total_4f=row["total_4f"],
                        total_3f=row["total_3f"],
                        total_2f=row["total_2f"],
                        lap_3f=row["lap_3f"],
                        lap_2f=row["lap_2f"],
                        lap_1f=row["lap_1f"],
                    )
                )
        return result

    def list_saved_features_by_race(
        self,
        race_id: str,
        feature_version: str,
    ) -> list[SavedWorkoutFeature]:
        with sqlite_connection(self._db_path) as connection:
            exists = connection.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'runner_feature_workout'"
            ).fetchone()[0]
            if not exists:
                return []

        sql = """
            SELECT
              f.race_id,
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
              f.feature_version
            FROM runner_feature_workout f
            LEFT JOIN entries e
              ON e.race_id = f.race_id
             AND e.horse_id = f.horse_id
            LEFT JOIN horses h
              ON h.horse_id = f.horse_id
            WHERE f.race_id = ?
              AND f.feature_version = ?
            ORDER BY e.horse_no, f.horse_id
        """
        with sqlite_connection(self._db_path) as connection:
            rows = connection.execute(sql, [race_id, feature_version]).fetchall()
        return [
            SavedWorkoutFeature(
                race_id=row["race_id"],
                horse_id=row["horse_id"],
                horse_name=row["horse_name"],
                horse_no=row["horse_no"],
                latest_workout_date=row["latest_workout_date"],
                days_since_latest_workout=row["days_since_latest_workout"],
                workout_count_7d=row["workout_count_7d"],
                workout_count_14d=row["workout_count_14d"],
                workout_count_30d=row["workout_count_30d"],
                latest_course_type=row["latest_course_type"],
                latest_distance=row["latest_distance"],
                latest_time=row["latest_time"],
                latest_last_3f=row["latest_last_3f"],
                latest_last_1f=row["latest_last_1f"],
                best_time_30d=row["best_time_30d"],
                avg_time_30d=row["avg_time_30d"],
                workout_intensity_score=row["workout_intensity_score"],
                workout_freshness_score=row["workout_freshness_score"],
                workout_feature_confidence=row["workout_feature_confidence"],
                workout_comment=row["workout_comment"],
                feature_version=row["feature_version"],
            )
            for row in rows
        ]


def lookback_start(target_date: str, days: int = 30) -> str:
    return (date.fromisoformat(target_date) - timedelta(days=days)).isoformat()
