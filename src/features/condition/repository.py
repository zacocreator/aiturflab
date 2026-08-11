from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from src.common.sqlite_connection import sqlite_connection


@dataclass(frozen=True)
class TargetRunner:
    race_id: str
    horse_id: str
    race_date: str
    course_name: str
    surface: str
    distance: int
    track_condition: str
    class_name: str | None
    horse_no: int
    horse_name: str | None


@dataclass(frozen=True)
class PastRun:
    race_id: str
    horse_id: str
    race_date: str
    course_name: str
    surface: str
    distance: int
    track_condition: str
    finish_position: int | None


@dataclass(frozen=True)
class SavedConditionFeature:
    race_id: str
    horse_id: str
    horse_name: str | None
    horse_no: int | None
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


class ConditionRepository:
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
              r.date AS race_date,
              r.course_name,
              r.surface,
              r.distance,
              r.track_condition,
              r.class_name,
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
            TargetRunner(
                race_id=row["race_id"],
                horse_id=row["horse_id"],
                race_date=row["race_date"],
                course_name=row["course_name"],
                surface=row["surface"],
                distance=int(row["distance"]),
                track_condition=row["track_condition"],
                class_name=row["class_name"],
                horse_no=int(row["horse_no"]),
                horse_name=row["horse_name"],
            )
            for row in rows
        ]

    def load_past_runs_for_horses(
        self,
        horse_ids: list[str],
        end_date: str,
    ) -> dict[str, list[PastRun]]:
        if not horse_ids:
            return {}

        result: dict[str, list[PastRun]] = {}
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
                  r.track_condition,
                  rs.finish_position
                FROM results rs
                INNER JOIN races r
                  ON r.race_id = rs.race_id
                WHERE rs.horse_id IN ({placeholders})
                  AND r.date < ?
                ORDER BY rs.horse_id, r.date, rs.race_id
            """
            with sqlite_connection(self._db_path) as connection:
                rows = connection.execute(sql, [*batch, end_date]).fetchall()
            for row in rows:
                result.setdefault(row["horse_id"], []).append(
                    PastRun(
                        race_id=row["race_id"],
                        horse_id=row["horse_id"],
                        race_date=row["race_date"],
                        course_name=row["course_name"],
                        surface=row["surface"],
                        distance=int(row["distance"]),
                        track_condition=row["track_condition"],
                        finish_position=to_int(row["finish_position"]),
                    )
                )
        return result

    def list_saved_features_by_race(self, race_id: str, feature_version: str) -> list[SavedConditionFeature]:
        with sqlite_connection(self._db_path) as connection:
            exists = connection.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'runner_feature_condition'"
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
                  f.distance_fit_score,
                  f.course_fit_score,
                  f.surface_fit_score,
                  f.going_fit_score,
                  f.rotation_fit_score,
                  f.same_condition_runs,
                  f.similar_condition_runs,
                  f.same_condition_place_rate,
                  f.condition_feature_confidence,
                  f.feature_version
                FROM runner_feature_condition f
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
            SavedConditionFeature(
                race_id=row["race_id"],
                horse_id=row["horse_id"],
                horse_name=row["horse_name"],
                horse_no=to_int(row["horse_no"]),
                distance_fit_score=to_float(row["distance_fit_score"]),
                course_fit_score=to_float(row["course_fit_score"]),
                surface_fit_score=to_float(row["surface_fit_score"]),
                going_fit_score=to_float(row["going_fit_score"]),
                rotation_fit_score=to_float(row["rotation_fit_score"]),
                same_condition_runs=int(row["same_condition_runs"]),
                similar_condition_runs=int(row["similar_condition_runs"]),
                same_condition_place_rate=to_float(row["same_condition_place_rate"]),
                condition_feature_confidence=float(row["condition_feature_confidence"]),
                feature_version=row["feature_version"],
            )
            for row in rows
        ]


def to_int(value: object) -> int | None:
    return None if value is None else int(value)


def to_float(value: object) -> float | None:
    return None if value is None else float(value)
