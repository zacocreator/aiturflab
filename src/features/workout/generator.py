from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import mean

from src.common.sqlite_connection import sqlite_connection
from src.features.workout.repository import TargetRunner, WorkoutRecord, WorkoutRepository, lookback_start
from src.features.workout.schema import RUNNER_FEATURE_WORKOUT_DDL, RUNNER_FEATURE_WORKOUT_INDEXES_DDL


FEATURE_VERSION = "feature_v0.2.0"


@dataclass(frozen=True)
class RunnerWorkoutFeatureRow:
    race_id: str
    horse_id: str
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
    feature_run_id: str | None
    created_at: str
    updated_at: str


class RunnerFeatureWorkoutGenerator:
    def __init__(self, db_path: str | Path) -> None:
        self._db_path = db_path
        self._repository = WorkoutRepository(db_path)

    def ensure_schema(self) -> None:
        with sqlite_connection(self._db_path) as connection:
            connection.execute(RUNNER_FEATURE_WORKOUT_DDL)
            for ddl in RUNNER_FEATURE_WORKOUT_INDEXES_DDL:
                connection.execute(ddl)
            connection.commit()

    def generate_for_race_ids(
        self,
        race_ids: list[str],
        feature_version: str = FEATURE_VERSION,
        feature_run_id: str | None = None,
    ) -> int:
        self.ensure_schema()
        targets = self._repository.list_target_runners_by_race_ids(race_ids)
        if not targets:
            return 0

        min_race_date = min(target.race_date for target in targets)
        max_race_date = max(target.race_date for target in targets)
        horse_ids = sorted({target.horse_id for target in targets if target.horse_id})
        workouts_by_horse = self._repository.load_workouts_for_horses(
            horse_ids=horse_ids,
            start_date=lookback_start(min_race_date),
            end_date=max_race_date,
        )

        timestamp = datetime.now(timezone.utc).isoformat()
        rows = [
            build_runner_workout_feature_row(
                target=target,
                workouts=workouts_by_horse.get(target.horse_id, []),
                feature_version=feature_version,
                feature_run_id=feature_run_id,
                timestamp=timestamp,
            )
            for target in targets
        ]

        with sqlite_connection(self._db_path) as connection:
            placeholders = ",".join(["?"] * len(race_ids))
            connection.execute(
                f"""
                DELETE FROM runner_feature_workout
                WHERE feature_version = ?
                  AND race_id IN ({placeholders})
                """,
                [feature_version, *race_ids],
            )
            connection.executemany(
                """
                INSERT INTO runner_feature_workout (
                  race_id,
                  horse_id,
                  latest_workout_date,
                  days_since_latest_workout,
                  workout_count_7d,
                  workout_count_14d,
                  workout_count_30d,
                  latest_course_type,
                  latest_distance,
                  latest_time,
                  latest_last_3f,
                  latest_last_1f,
                  best_time_30d,
                  avg_time_30d,
                  workout_intensity_score,
                  workout_freshness_score,
                  workout_feature_confidence,
                  workout_comment,
                  feature_version,
                  feature_run_id,
                  created_at,
                  updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        row.race_id,
                        row.horse_id,
                        row.latest_workout_date,
                        row.days_since_latest_workout,
                        row.workout_count_7d,
                        row.workout_count_14d,
                        row.workout_count_30d,
                        row.latest_course_type,
                        row.latest_distance,
                        row.latest_time,
                        row.latest_last_3f,
                        row.latest_last_1f,
                        row.best_time_30d,
                        row.avg_time_30d,
                        row.workout_intensity_score,
                        row.workout_freshness_score,
                        row.workout_feature_confidence,
                        row.workout_comment,
                        row.feature_version,
                        row.feature_run_id,
                        row.created_at,
                        row.updated_at,
                    )
                    for row in rows
                ],
            )
            connection.commit()
        return len(rows)


def build_runner_workout_feature_row(
    target: TargetRunner,
    workouts: list[WorkoutRecord],
    feature_version: str,
    feature_run_id: str | None,
    timestamp: str,
) -> RunnerWorkoutFeatureRow:
    target_day = date.fromisoformat(target.race_date)
    prior_workouts = [
        workout
        for workout in workouts
        if workout.training_date < target.race_date
        and date.fromisoformat(workout.training_date) >= (target_day - timedelta(days=30))
    ]
    latest_workout = prior_workouts[-1] if prior_workouts else None

    count_7d = count_within_days(prior_workouts, target.race_date, 7)
    count_14d = count_within_days(prior_workouts, target.race_date, 14)
    count_30d = len(prior_workouts)

    latest_course_type = normalize_course_type(latest_workout.training_type) if latest_workout else None
    latest_distance, latest_time = estimate_distance_and_time(latest_workout) if latest_workout else (None, None)
    latest_last_3f = calculate_last_3f(latest_workout) if latest_workout else None
    latest_last_1f = positive_or_none(latest_workout.lap_1f) if latest_workout else None
    latest_workout_date = latest_workout.training_date if latest_workout else None
    days_since = days_since_latest(latest_workout_date, target.race_date)

    positive_times = [time_value for workout in prior_workouts if (time_value := estimate_distance_and_time(workout)[1]) is not None]
    best_time_30d = round(min(positive_times), 3) if positive_times else None
    avg_time_30d = round(mean(positive_times), 3) if positive_times else None

    intensity_score = compute_intensity_score(
        latest_distance=latest_distance,
        latest_last_1f=latest_last_1f,
        count_7d=count_7d,
        count_14d=count_14d,
    )
    freshness_score = compute_freshness_score(days_since)
    confidence = compute_workout_feature_confidence(
        count_7d=count_7d,
        count_14d=count_14d,
        count_30d=count_30d,
        latest_time=latest_time,
        latest_last_1f=latest_last_1f,
        latest_course_type=latest_course_type,
    )
    workout_comment = build_workout_comment(
        latest_course_type=latest_course_type,
        latest_distance=latest_distance,
        days_since_latest_workout=days_since,
        latest_last_1f=latest_last_1f,
        workout_count_30d=count_30d,
        confidence=confidence,
    )

    return RunnerWorkoutFeatureRow(
        race_id=target.race_id,
        horse_id=target.horse_id,
        latest_workout_date=latest_workout_date,
        days_since_latest_workout=days_since,
        workout_count_7d=count_7d,
        workout_count_14d=count_14d,
        workout_count_30d=count_30d,
        latest_course_type=latest_course_type,
        latest_distance=latest_distance,
        latest_time=round(latest_time, 3) if latest_time is not None else None,
        latest_last_3f=round(latest_last_3f, 3) if latest_last_3f is not None else None,
        latest_last_1f=round(latest_last_1f, 3) if latest_last_1f is not None else None,
        best_time_30d=best_time_30d,
        avg_time_30d=avg_time_30d,
        workout_intensity_score=intensity_score,
        workout_freshness_score=freshness_score,
        workout_feature_confidence=confidence,
        workout_comment=workout_comment,
        feature_version=feature_version,
        feature_run_id=feature_run_id,
        created_at=timestamp,
        updated_at=timestamp,
    )


def normalize_course_type(training_type: str | None) -> str:
    if training_type == "HANRO":
        return "HANRO"
    if training_type == "WOOD":
        return "WOOD"
    return "UNKNOWN"


def estimate_distance_and_time(workout: WorkoutRecord) -> tuple[int | None, float | None]:
    candidates = [
        (10, workout.total_10f),
        (9, workout.total_9f),
        (8, workout.total_8f),
        (7, workout.total_7f),
        (6, workout.total_6f),
        (5, workout.total_5f),
        (4, workout.total_4f),
        (3, workout.total_3f),
        (2, workout.total_2f),
    ]
    for furlong, value in candidates:
        positive_value = positive_or_none(value)
        if positive_value is not None:
            return furlong, positive_value
    return None, None


def calculate_last_3f(workout: WorkoutRecord) -> float | None:
    lap_3f = positive_or_none(workout.lap_3f)
    lap_2f = positive_or_none(workout.lap_2f)
    lap_1f = positive_or_none(workout.lap_1f)
    if lap_3f is None or lap_2f is None or lap_1f is None:
        return None
    return lap_3f + lap_2f + lap_1f


def count_within_days(workouts: list[WorkoutRecord], target_date: str, days: int) -> int:
    target_day = date.fromisoformat(target_date)
    lower_bound = target_day - timedelta(days=days)
    return sum(1 for workout in workouts if date.fromisoformat(workout.training_date) >= lower_bound)


def days_since_latest(latest_workout_date: str | None, target_date: str) -> int | None:
    if latest_workout_date is None:
        return None
    return (date.fromisoformat(target_date) - date.fromisoformat(latest_workout_date)).days


def compute_intensity_score(
    latest_distance: int | None,
    latest_last_1f: float | None,
    count_7d: int,
    count_14d: int,
) -> float | None:
    if latest_distance is None:
        return None

    distance_component = min(60.0, latest_distance * 6.0)
    count_component = min(20.0, count_7d * 6.0 + max(0, count_14d - count_7d) * 2.0)
    last_1f_component = 0.0
    if latest_last_1f is not None:
        if latest_last_1f <= 12.0:
            last_1f_component = 20.0
        elif latest_last_1f <= 12.5:
            last_1f_component = 16.0
        elif latest_last_1f <= 13.0:
            last_1f_component = 12.0
        elif latest_last_1f <= 13.5:
            last_1f_component = 8.0
        else:
            last_1f_component = 4.0
    return round(min(100.0, distance_component + count_component + last_1f_component), 3)


def compute_freshness_score(days_since_latest_workout: int | None) -> float | None:
    if days_since_latest_workout is None:
        return None
    if days_since_latest_workout <= 3:
        return 90.0
    if days_since_latest_workout <= 7:
        return 80.0
    if days_since_latest_workout <= 14:
        return 60.0
    if days_since_latest_workout <= 21:
        return 40.0
    if days_since_latest_workout <= 30:
        return 20.0
    return 0.0


def compute_workout_feature_confidence(
    count_7d: int,
    count_14d: int,
    count_30d: int,
    latest_time: float | None,
    latest_last_1f: float | None,
    latest_course_type: str | None,
) -> float:
    if count_30d == 0:
        return 0.0
    if count_7d >= 2 and latest_time is not None and latest_last_1f is not None:
        confidence = 0.9
    elif count_7d >= 1 and latest_last_1f is not None:
        confidence = 0.8
    elif count_14d >= 2:
        confidence = 0.7
    elif count_30d >= 2:
        confidence = 0.5
    else:
        confidence = 0.3

    if latest_time is None and latest_last_1f is None:
        confidence = min(confidence, 0.5)
    elif latest_last_1f is None:
        confidence = min(confidence, 0.8)
    if latest_course_type == "UNKNOWN":
        confidence -= 0.1
    return round(max(0.0, min(0.9, confidence)), 3)


def build_workout_comment(
    latest_course_type: str | None,
    latest_distance: int | None,
    days_since_latest_workout: int | None,
    latest_last_1f: float | None,
    workout_count_30d: int,
    confidence: float,
) -> str | None:
    if workout_count_30d == 0:
        return "近30日で調教記録なし。参考度は低め。"

    parts: list[str] = []
    if latest_course_type in {"HANRO", "WOOD"} and latest_distance is not None:
        parts.append(f"直近は{latest_course_type}{latest_distance}F。")
    elif latest_course_type == "UNKNOWN":
        parts.append("直近のコース種別は判定保留。")

    if days_since_latest_workout is not None:
        if days_since_latest_workout <= 3:
            parts.append("直近3日以内に時計あり。")
        elif days_since_latest_workout <= 7:
            parts.append("1週以内に時計あり。")
        else:
            parts.append(f"最終時計は{days_since_latest_workout}日前。")

    if latest_last_1f is not None:
        if latest_last_1f <= 12.5:
            parts.append("終い1Fは軽快。")
        elif latest_last_1f <= 13.5:
            parts.append("終い1Fは標準圏。")
        else:
            parts.append("終い1Fは強調材料までは薄め。")

    if workout_count_30d >= 3:
        parts.append("本数は十分。")
    elif workout_count_30d == 1:
        parts.append("本数はまだ少なめ。")

    if confidence <= 0.5:
        parts.append("参考度は低め。")
    return " ".join(parts[:4]) if parts else None


def positive_or_none(value: float | None) -> float | None:
    if value is None or value <= 0:
        return None
    return float(value)
