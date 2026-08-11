from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import mean

from src.common.sqlite_connection import sqlite_connection
from src.features.condition.repository import ConditionRepository, PastRun, TargetRunner
from src.features.condition.schema import (
    RUNNER_FEATURE_CONDITION_DDL,
    RUNNER_FEATURE_CONDITION_INDEXES_DDL,
)


FEATURE_VERSION = "feature_v0.3.0"


@dataclass(frozen=True)
class RunnerConditionFeatureRow:
    race_id: str
    horse_id: str
    distance_fit_score: float | None
    course_fit_score: float | None
    surface_fit_score: float | None
    going_fit_score: float | None
    rotation_fit_score: float | None
    same_condition_runs: int
    similar_condition_runs: int
    same_condition_place_rate: float | None
    condition_feature_confidence: float
    feature_version: str
    feature_run_id: str | None
    created_at: str
    updated_at: str


class RunnerFeatureConditionGenerator:
    def __init__(self, db_path: str | Path) -> None:
        self._db_path = db_path
        self._repository = ConditionRepository(db_path)

    def ensure_schema(self) -> None:
        with sqlite_connection(self._db_path) as connection:
            connection.execute(RUNNER_FEATURE_CONDITION_DDL)
            for ddl in RUNNER_FEATURE_CONDITION_INDEXES_DDL:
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

        max_race_date = max(target.race_date for target in targets)
        horse_ids = sorted({target.horse_id for target in targets if target.horse_id})
        past_runs_by_horse = self._repository.load_past_runs_for_horses(horse_ids=horse_ids, end_date=max_race_date)

        timestamp = datetime.now(timezone.utc).isoformat()
        rows = [
            build_runner_condition_feature_row(
                target=target,
                prior_runs=select_prior_runs(past_runs_by_horse.get(target.horse_id, []), target.race_date, target.race_id),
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
                DELETE FROM runner_feature_condition
                WHERE feature_version = ?
                  AND race_id IN ({placeholders})
                """,
                [feature_version, *race_ids],
            )
            connection.executemany(
                """
                INSERT INTO runner_feature_condition (
                  race_id,
                  horse_id,
                  distance_fit_score,
                  course_fit_score,
                  surface_fit_score,
                  going_fit_score,
                  rotation_fit_score,
                  same_condition_runs,
                  similar_condition_runs,
                  same_condition_place_rate,
                  condition_feature_confidence,
                  feature_version,
                  feature_run_id,
                  created_at,
                  updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        row.race_id,
                        row.horse_id,
                        row.distance_fit_score,
                        row.course_fit_score,
                        row.surface_fit_score,
                        row.going_fit_score,
                        row.rotation_fit_score,
                        row.same_condition_runs,
                        row.similar_condition_runs,
                        row.same_condition_place_rate,
                        row.condition_feature_confidence,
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


def build_runner_condition_feature_row(
    target: TargetRunner,
    prior_runs: list[PastRun],
    feature_version: str,
    feature_run_id: str | None,
    timestamp: str,
) -> RunnerConditionFeatureRow:
    if not prior_runs:
        return RunnerConditionFeatureRow(
            race_id=target.race_id,
            horse_id=target.horse_id,
            distance_fit_score=None,
            course_fit_score=None,
            surface_fit_score=None,
            going_fit_score=None,
            rotation_fit_score=None,
            same_condition_runs=0,
            similar_condition_runs=0,
            same_condition_place_rate=None,
            condition_feature_confidence=0.0,
            feature_version=feature_version,
            feature_run_id=feature_run_id,
            created_at=timestamp,
            updated_at=timestamp,
        )

    target_band = distance_band(target.distance)
    distance_runs = [run for run in prior_runs if distance_band(run.distance) == target_band]
    course_runs = [run for run in prior_runs if run.course_name == target.course_name]
    surface_runs = [run for run in prior_runs if run.surface == target.surface]
    going_runs = [run for run in surface_runs if normalize_going(run.track_condition) == normalize_going(target.track_condition)]
    exact_core_runs = [
        run
        for run in prior_runs
        if run.course_name == target.course_name
        and run.surface == target.surface
        and distance_band(run.distance) == target_band
    ]
    similar_runs = [
        run
        for run in prior_runs
        if run.surface == target.surface and is_similar_distance_band(distance_band(run.distance), target_band)
    ]

    distance_fit_score = score_runs(distance_runs, threshold=5)
    course_fit_score = score_runs(course_runs, threshold=5)
    surface_fit_score = score_runs(surface_runs, threshold=6)
    going_fit_score = score_runs(going_runs, threshold=4)
    rotation_fit_score = compute_rotation_fit_score(prior_runs[-1].race_date, target.race_date)
    same_condition_place_rate = place_rate(exact_core_runs)
    confidence = compute_condition_feature_confidence(
        prior_run_count=len(prior_runs),
        exact_core_count=len(exact_core_runs),
        similar_count=len(similar_runs),
        surface_count=len(surface_runs),
    )

    return RunnerConditionFeatureRow(
        race_id=target.race_id,
        horse_id=target.horse_id,
        distance_fit_score=distance_fit_score,
        course_fit_score=course_fit_score,
        surface_fit_score=surface_fit_score,
        going_fit_score=going_fit_score,
        rotation_fit_score=rotation_fit_score,
        same_condition_runs=len(exact_core_runs),
        similar_condition_runs=len(similar_runs),
        same_condition_place_rate=same_condition_place_rate,
        condition_feature_confidence=confidence,
        feature_version=feature_version,
        feature_run_id=feature_run_id,
        created_at=timestamp,
        updated_at=timestamp,
    )


def select_prior_runs(horse_runs: list[PastRun], target_date: str, target_race_id: str) -> list[PastRun]:
    if not horse_runs:
        return []
    run_dates = [run.race_date for run in horse_runs]
    stop_index = bisect_left(run_dates, target_date)
    return [run for run in horse_runs[:stop_index] if run.race_id != target_race_id]


def distance_band(distance: int) -> str:
    if distance <= 1400:
        return "sprint"
    if distance <= 1800:
        return "mile"
    if distance <= 2200:
        return "middle"
    return "long"


def is_similar_distance_band(candidate_band: str, target_band: str) -> bool:
    if candidate_band == target_band:
        return True
    order = ["sprint", "mile", "middle", "long"]
    candidate_index = order.index(candidate_band)
    target_index = order.index(target_band)
    return abs(candidate_index - target_index) == 1


def normalize_going(track_condition: str | None) -> str:
    value = (track_condition or "").strip().lower()
    return value or "unknown"


def outcome_score(finish_position: int | None) -> float:
    if finish_position is None or finish_position <= 0:
        return 50.0
    if finish_position == 1:
        return 100.0
    if finish_position <= 3:
        return 80.0
    if finish_position <= 5:
        return 60.0
    if finish_position <= 9:
        return 40.0
    return 20.0


def score_runs(runs: list[PastRun], threshold: int) -> float | None:
    if not runs:
        return None
    raw = mean(outcome_score(run.finish_position) for run in runs)
    shrink_factor = min(len(runs) / threshold, 1.0)
    adjusted = 50.0 + ((raw - 50.0) * shrink_factor)
    return round(adjusted, 3)


def place_rate(runs: list[PastRun]) -> float | None:
    if not runs:
        return None
    places = sum(1 for run in runs if run.finish_position is not None and run.finish_position <= 3)
    return round(places / len(runs), 3)


def compute_rotation_fit_score(last_race_date: str, target_race_date: str) -> float:
    gap_days = (date.fromisoformat(target_race_date) - date.fromisoformat(last_race_date)).days
    if 7 <= gap_days <= 35:
        return 80.0
    if 36 <= gap_days <= 90:
        return 60.0
    if 91 <= gap_days <= 180:
        return 45.0
    if gap_days >= 181:
        return 30.0
    return 50.0


def compute_condition_feature_confidence(
    prior_run_count: int,
    exact_core_count: int,
    similar_count: int,
    surface_count: int,
) -> float:
    if prior_run_count == 0:
        return 0.0
    if exact_core_count >= 5 and similar_count >= 8:
        return 0.9
    if exact_core_count >= 3:
        return 0.8
    if exact_core_count >= 1:
        return 0.6
    if similar_count >= 3:
        return 0.5
    if similar_count >= 1:
        return 0.3
    if surface_count >= 1:
        return 0.3
    return 0.2
