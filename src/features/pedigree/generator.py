from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

from src.common.sqlite_connection import sqlite_connection
from src.features.pedigree.repository import PedigreePastRun, PedigreeRepository, TargetPedigreeRunner
from src.features.pedigree.schema import (
    RUNNER_FEATURE_PEDIGREE_DDL,
    RUNNER_FEATURE_PEDIGREE_INDEXES_DDL,
)


FEATURE_VERSION = "feature_v0.4.1"


@dataclass(frozen=True)
class RunnerPedigreeFeatureRow:
    race_id: str
    horse_id: str
    sire_id: str | None
    sire_name: str | None
    broodmare_sire_id: str | None
    broodmare_sire_name: str | None
    sire_distance_fit_score: float | None
    sire_surface_fit_score: float | None
    sire_course_fit_score: float | None
    bms_distance_fit_score: float | None
    bms_surface_fit_score: float | None
    pedigree_condition_score: float | None
    sire_sample_count: int
    bms_sample_count: int
    similar_pedigree_runs: int
    pedigree_feature_confidence: float
    feature_version: str
    feature_run_id: str | None
    created_at: str
    updated_at: str


class RunnerFeaturePedigreeGenerator:
    def __init__(self, db_path: str | Path) -> None:
        self._db_path = db_path
        self._repository = PedigreeRepository(db_path)

    def ensure_schema(self) -> None:
        with sqlite_connection(self._db_path) as connection:
            connection.execute(RUNNER_FEATURE_PEDIGREE_DDL)
            for ddl in RUNNER_FEATURE_PEDIGREE_INDEXES_DDL:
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
        sire_names = [target.sire_name for target in targets if target.sire_name]
        bms_names = [target.broodmare_sire_name for target in targets if target.broodmare_sire_name]
        past_runs = self._repository.load_past_runs_for_pedigree_names(
            sire_names=sire_names,
            broodmare_sire_names=bms_names,
            end_date=max_race_date,
        )
        past_runs_by_sire = build_runs_by_key(past_runs, key_name="sire")
        past_runs_by_bms = build_runs_by_key(past_runs, key_name="bms")

        timestamp = datetime.now(timezone.utc).isoformat()
        rows = []
        for target in targets:
            sire_runs = select_prior_runs(
                past_runs_by_sire.get(target.sire_name or "", []),
                target.race_date,
                target.race_id,
            )
            bms_runs = select_prior_runs(
                past_runs_by_bms.get(target.broodmare_sire_name or "", []),
                target.race_date,
                target.race_id,
            )
            rows.append(
                build_runner_pedigree_feature_row(
                    target=target,
                    sire_runs=sire_runs,
                    bms_runs=bms_runs,
                    feature_version=feature_version,
                    feature_run_id=feature_run_id,
                    timestamp=timestamp,
                )
            )

        with sqlite_connection(self._db_path) as connection:
            placeholders = ",".join(["?"] * len(race_ids))
            connection.execute(
                f"""
                DELETE FROM runner_feature_pedigree
                WHERE feature_version = ?
                  AND race_id IN ({placeholders})
                """,
                [feature_version, *race_ids],
            )
            connection.executemany(
                """
                INSERT INTO runner_feature_pedigree (
                  race_id,
                  horse_id,
                  sire_id,
                  sire_name,
                  broodmare_sire_id,
                  broodmare_sire_name,
                  sire_distance_fit_score,
                  sire_surface_fit_score,
                  sire_course_fit_score,
                  bms_distance_fit_score,
                  bms_surface_fit_score,
                  pedigree_condition_score,
                  sire_sample_count,
                  bms_sample_count,
                  similar_pedigree_runs,
                  pedigree_feature_confidence,
                  feature_version,
                  feature_run_id,
                  created_at,
                  updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        row.race_id,
                        row.horse_id,
                        row.sire_id,
                        row.sire_name,
                        row.broodmare_sire_id,
                        row.broodmare_sire_name,
                        row.sire_distance_fit_score,
                        row.sire_surface_fit_score,
                        row.sire_course_fit_score,
                        row.bms_distance_fit_score,
                        row.bms_surface_fit_score,
                        row.pedigree_condition_score,
                        row.sire_sample_count,
                        row.bms_sample_count,
                        row.similar_pedigree_runs,
                        row.pedigree_feature_confidence,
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


def build_runner_pedigree_feature_row(
    target: TargetPedigreeRunner,
    sire_runs: list[PedigreePastRun],
    bms_runs: list[PedigreePastRun],
    feature_version: str,
    feature_run_id: str | None,
    timestamp: str,
) -> RunnerPedigreeFeatureRow:
    sire_distance_runs = [run for run in sire_runs if distance_band(run.distance) == distance_band(target.distance)]
    sire_surface_runs = [run for run in sire_runs if run.surface == target.surface]
    sire_course_runs = [run for run in sire_runs if run.course_name == target.course_name]
    bms_distance_runs = [run for run in bms_runs if distance_band(run.distance) == distance_band(target.distance)]
    bms_surface_runs = [run for run in bms_runs if run.surface == target.surface]
    similar_sire_runs = [
        run for run in sire_runs if run.surface == target.surface and is_similar_distance_band(distance_band(run.distance), distance_band(target.distance))
    ]
    similar_bms_runs = [
        run for run in bms_runs if run.surface == target.surface and is_similar_distance_band(distance_band(run.distance), distance_band(target.distance))
    ]
    similar_pedigree_runs = len({(run.race_id, run.horse_id) for run in [*similar_sire_runs, *similar_bms_runs]})

    sire_distance_fit_score = score_runs(sire_distance_runs, threshold=12)
    sire_surface_fit_score = score_runs(sire_surface_runs, threshold=14)
    sire_course_fit_score = score_runs(sire_course_runs, threshold=10)
    bms_distance_fit_score = score_runs(bms_distance_runs, threshold=10)
    bms_surface_fit_score = score_runs(bms_surface_runs, threshold=12)

    confidence = compute_pedigree_feature_confidence(
        sire_sample_count=len(sire_runs),
        bms_sample_count=len(bms_runs),
        sire_condition_count=len(similar_sire_runs),
        bms_condition_count=len(similar_bms_runs),
        similar_pedigree_runs=similar_pedigree_runs,
    )
    pedigree_condition_score = compute_pedigree_condition_score(
        sire_distance_fit_score=sire_distance_fit_score,
        sire_surface_fit_score=sire_surface_fit_score,
        sire_course_fit_score=sire_course_fit_score,
        bms_distance_fit_score=bms_distance_fit_score,
        bms_surface_fit_score=bms_surface_fit_score,
        confidence=confidence,
    )

    return RunnerPedigreeFeatureRow(
        race_id=target.race_id,
        horse_id=target.horse_id,
        sire_id=target.sire_id,
        sire_name=target.sire_name,
        broodmare_sire_id=target.broodmare_sire_id,
        broodmare_sire_name=target.broodmare_sire_name,
        sire_distance_fit_score=sire_distance_fit_score,
        sire_surface_fit_score=sire_surface_fit_score,
        sire_course_fit_score=sire_course_fit_score,
        bms_distance_fit_score=bms_distance_fit_score,
        bms_surface_fit_score=bms_surface_fit_score,
        pedigree_condition_score=pedigree_condition_score,
        sire_sample_count=len(sire_runs),
        bms_sample_count=len(bms_runs),
        similar_pedigree_runs=similar_pedigree_runs,
        pedigree_feature_confidence=confidence,
        feature_version=feature_version,
        feature_run_id=feature_run_id,
        created_at=timestamp,
        updated_at=timestamp,
    )


def build_runs_by_key(past_runs: list[PedigreePastRun], key_name: str) -> dict[str, list[PedigreePastRun]]:
    result: dict[str, list[PedigreePastRun]] = {}
    for run in past_runs:
        key = run.sire_name if key_name == "sire" else run.broodmare_sire_name
        if key:
            result.setdefault(key, []).append(run)
    return result


def select_prior_runs(horse_runs: list[PedigreePastRun], target_date: str, target_race_id: str) -> list[PedigreePastRun]:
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
    return abs(order.index(candidate_band) - order.index(target_band)) == 1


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


def score_runs(runs: list[PedigreePastRun], threshold: int) -> float | None:
    if not runs:
        return None
    raw = mean(outcome_score(run.finish_position) for run in runs)
    shrink_factor = min(len(runs) / threshold, 1.0)
    adjusted = 50.0 + ((raw - 50.0) * shrink_factor)
    return round(adjusted, 3)


def compute_pedigree_feature_confidence(
    sire_sample_count: int,
    bms_sample_count: int,
    sire_condition_count: int,
    bms_condition_count: int,
    similar_pedigree_runs: int,
) -> float:
    if sire_sample_count <= 0 and bms_sample_count <= 0:
        return 0.0
    if sire_condition_count >= 10 and bms_condition_count >= 6 and similar_pedigree_runs >= 12:
        return 0.9
    if sire_condition_count >= 7 and bms_condition_count >= 3 and similar_pedigree_runs >= 8:
        return 0.8
    if sire_condition_count >= 4 and bms_condition_count >= 2 and similar_pedigree_runs >= 5:
        return 0.7
    if sire_condition_count >= 3:
        return 0.5
    if sire_sample_count >= 1 or bms_sample_count >= 1:
        return 0.3
    return 0.2


def compute_pedigree_condition_score(
    sire_distance_fit_score: float | None,
    sire_surface_fit_score: float | None,
    sire_course_fit_score: float | None,
    bms_distance_fit_score: float | None,
    bms_surface_fit_score: float | None,
    confidence: float,
) -> float | None:
    components = [
        sire_distance_fit_score,
        sire_surface_fit_score,
        sire_course_fit_score,
        bms_distance_fit_score,
        bms_surface_fit_score,
    ]
    if all(value is None for value in components) or confidence <= 0.0:
        return None
    sire_distance = sire_distance_fit_score if sire_distance_fit_score is not None else 50.0
    sire_surface = sire_surface_fit_score if sire_surface_fit_score is not None else 50.0
    sire_course = sire_course_fit_score if sire_course_fit_score is not None else 50.0
    bms_distance = bms_distance_fit_score if bms_distance_fit_score is not None else 50.0
    bms_surface = bms_surface_fit_score if bms_surface_fit_score is not None else 50.0
    sample_confidence = 50.0 + (confidence * 50.0)
    weighted = (
        (sire_distance * 0.30)
        + (sire_surface * 0.25)
        + (sire_course * 0.15)
        + (bms_distance * 0.15)
        + (bms_surface * 0.10)
        + (sample_confidence * 0.05)
    )
    return round(weighted, 3)
