from __future__ import annotations

import sqlite3
from bisect import bisect_left
from itertools import islice
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import mean

from src.common.sqlite_connection import sqlite_connection
from src.features.time_index.generator import FEATURE_VERSION
from src.features.time_index.schema import (
    RUNNER_FEATURE_TIME_INDEX_DDL,
    RUNNER_FEATURE_TIME_INDEX_INDEXES_DDL,
)


@dataclass(frozen=True)
class PastRun:
    race_id: str
    race_date: str
    course_name: str
    surface: str
    distance: int
    time_index_score: float
    time_index_confidence: float


@dataclass(frozen=True)
class RunnerFeatureRow:
    race_id: str
    horse_id: str
    recent_n_runs: int
    recent_3_mean: float | None
    recent_5_mean: float | None
    recent_5_max: float | None
    recent_5_min: float | None
    last_time_index_score: float | None
    time_index_trend: float | None
    days_since_last_race: int | None
    same_course_mean: float | None
    same_distance_mean: float | None
    same_surface_mean: float | None
    feature_confidence: float
    feature_version: str
    computed_at: str


class RunnerFeatureTimeIndexGenerator:
    _HORSE_ID_BATCH_SIZE = 900

    def __init__(self, db_path: str | Path) -> None:
        self._db_path = db_path

    def ensure_schema(self) -> None:
        with sqlite_connection(self._db_path) as connection:
            connection.execute(RUNNER_FEATURE_TIME_INDEX_DDL)
            for ddl in RUNNER_FEATURE_TIME_INDEX_INDEXES_DDL:
                connection.execute(ddl)
            connection.commit()

    def generate(
        self,
        start_date: str,
        end_date: str,
        feature_version: str = FEATURE_VERSION,
    ) -> int:
        self.ensure_schema()
        computed_at = datetime.now(timezone.utc).isoformat()

        with sqlite_connection(self._db_path) as connection:
            targets = connection.execute(
                """
                SELECT
                  e.race_id,
                  e.horse_id,
                  r.date AS race_date,
                  r.course_name,
                  r.surface,
                  r.distance
                FROM entries e
                INNER JOIN races r
                  ON r.race_id = e.race_id
                WHERE r.date BETWEEN ? AND ?
                ORDER BY r.date, e.race_id, e.horse_id
                """,
                [start_date, end_date],
            ).fetchall()

            horse_ids = sorted({row["horse_id"] for row in targets if row["horse_id"]})
            past_runs_by_horse = self._load_past_runs(connection, horse_ids, end_date, feature_version)

            rows: list[RunnerFeatureRow] = []
            for target in targets:
                horse_runs = past_runs_by_horse.get(target["horse_id"], [])
                prior_runs = select_prior_runs(horse_runs, target["race_date"], target["race_id"])
                rows.append(
                    build_runner_feature_row(
                        race_id=target["race_id"],
                        horse_id=target["horse_id"],
                        target_date=target["race_date"],
                        target_course_name=target["course_name"],
                        target_surface=target["surface"],
                        target_distance=int(target["distance"]),
                        prior_runs=prior_runs,
                        feature_version=feature_version,
                        computed_at=computed_at,
                    )
                )

            connection.execute(
                """
                DELETE FROM runner_feature_time_index
                WHERE feature_version = ?
                  AND race_id IN (
                    SELECT race_id FROM races WHERE date BETWEEN ? AND ?
                  )
                """,
                [feature_version, start_date, end_date],
            )
            connection.executemany(
                """
                INSERT INTO runner_feature_time_index (
                  race_id,
                  horse_id,
                  recent_n_runs,
                  recent_3_mean,
                  recent_5_mean,
                  recent_5_max,
                  recent_5_min,
                  last_time_index_score,
                  time_index_trend,
                  days_since_last_race,
                  same_course_mean,
                  same_distance_mean,
                  same_surface_mean,
                  feature_confidence,
                  feature_version,
                  computed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        row.race_id,
                        row.horse_id,
                        row.recent_n_runs,
                        row.recent_3_mean,
                        row.recent_5_mean,
                        row.recent_5_max,
                        row.recent_5_min,
                        row.last_time_index_score,
                        row.time_index_trend,
                        row.days_since_last_race,
                        row.same_course_mean,
                        row.same_distance_mean,
                        row.same_surface_mean,
                        row.feature_confidence,
                        row.feature_version,
                        row.computed_at,
                    )
                    for row in rows
                ],
            )
            connection.commit()

        return len(rows)

    def _load_past_runs(
        self,
        connection: sqlite3.Connection,
        horse_ids: list[str],
        end_date: str,
        feature_version: str,
    ) -> dict[str, list[PastRun]]:
        if not horse_ids:
            return {}

        result: dict[str, list[PastRun]] = {}
        for horse_id_batch in chunked(horse_ids, self._HORSE_ID_BATCH_SIZE):
            placeholders = ",".join(["?"] * len(horse_id_batch))
            rows = connection.execute(
                f"""
                SELECT
                  s.horse_id,
                  s.race_id,
                  r.date AS race_date,
                  r.course_name,
                  r.surface,
                  r.distance,
                  s.time_index_score,
                  s.time_index_confidence
                FROM result_time_index_scores s
                INNER JOIN races r
                  ON r.race_id = s.race_id
                WHERE s.feature_version = ?
                  AND r.date < ?
                  AND s.time_index_score IS NOT NULL
                  AND s.horse_id IN ({placeholders})
                ORDER BY s.horse_id, r.date, s.race_id
                """,
                [feature_version, end_date, *horse_id_batch],
            ).fetchall()

            for row in rows:
                result.setdefault(row["horse_id"], []).append(
                    PastRun(
                        race_id=row["race_id"],
                        race_date=row["race_date"],
                        course_name=row["course_name"],
                        surface=row["surface"],
                        distance=int(row["distance"]),
                        time_index_score=float(row["time_index_score"]),
                        time_index_confidence=float(row["time_index_confidence"]),
                    )
                )
        return result


def select_prior_runs(horse_runs: list[PastRun], target_date: str, target_race_id: str) -> list[PastRun]:
    if not horse_runs:
        return []

    run_dates = [run.race_date for run in horse_runs]
    stop_index = bisect_left(run_dates, target_date)
    prior = [run for run in horse_runs[:stop_index] if run.race_id != target_race_id]
    return prior


def build_runner_feature_row(
    race_id: str,
    horse_id: str,
    target_date: str,
    target_course_name: str,
    target_surface: str,
    target_distance: int,
    prior_runs: list[PastRun],
    feature_version: str,
    computed_at: str,
) -> RunnerFeatureRow:
    recent_n_runs = len(prior_runs)
    if recent_n_runs == 0:
        return RunnerFeatureRow(
            race_id=race_id,
            horse_id=horse_id,
            recent_n_runs=0,
            recent_3_mean=None,
            recent_5_mean=None,
            recent_5_max=None,
            recent_5_min=None,
            last_time_index_score=None,
            time_index_trend=None,
            days_since_last_race=None,
            same_course_mean=None,
            same_distance_mean=None,
            same_surface_mean=None,
            feature_confidence=0.0,
            feature_version=feature_version,
            computed_at=computed_at,
        )

    recent_3 = prior_runs[-3:]
    recent_5 = prior_runs[-5:]
    recent_3_scores = [run.time_index_score for run in recent_3]
    recent_5_scores = [run.time_index_score for run in recent_5]
    last_run = prior_runs[-1]

    same_course_scores = [run.time_index_score for run in prior_runs if run.course_name == target_course_name]
    same_distance_scores = [run.time_index_score for run in prior_runs if run.distance == target_distance]
    same_surface_scores = [run.time_index_score for run in prior_runs if run.surface == target_surface]

    run_count_confidence = run_count_to_confidence(recent_n_runs)
    source_confidence = mean([run.time_index_confidence for run in recent_5])
    feature_confidence = round(min(run_count_confidence, source_confidence), 3)

    return RunnerFeatureRow(
        race_id=race_id,
        horse_id=horse_id,
        recent_n_runs=recent_n_runs,
        recent_3_mean=rounded_mean(recent_3_scores),
        recent_5_mean=rounded_mean(recent_5_scores),
        recent_5_max=round(max(recent_5_scores), 3),
        recent_5_min=round(min(recent_5_scores), 3),
        last_time_index_score=round(last_run.time_index_score, 3),
        time_index_trend=round(recent_5_scores[-1] - recent_5_scores[0], 3) if len(recent_5_scores) >= 2 else None,
        days_since_last_race=days_between(last_run.race_date, target_date),
        same_course_mean=rounded_mean(same_course_scores),
        same_distance_mean=rounded_mean(same_distance_scores),
        same_surface_mean=rounded_mean(same_surface_scores),
        feature_confidence=feature_confidence,
        feature_version=feature_version,
        computed_at=computed_at,
    )


def rounded_mean(values: list[float]) -> float | None:
    if not values:
        return None
    return round(mean(values), 3)


def days_between(from_date: str, to_date: str) -> int:
    start = date.fromisoformat(from_date)
    end = date.fromisoformat(to_date)
    return (end - start).days


def run_count_to_confidence(run_count: int) -> float:
    if run_count >= 5:
        return 1.0
    if run_count == 4:
        return 0.8
    if run_count == 3:
        return 0.6
    if run_count == 2:
        return 0.4
    if run_count == 1:
        return 0.2
    return 0.0


def chunked(values: list[str], chunk_size: int) -> list[list[str]]:
    iterator = iter(values)
    chunks: list[list[str]] = []
    while batch := list(islice(iterator, chunk_size)):
        chunks.append(batch)
    return chunks
