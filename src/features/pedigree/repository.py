from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from src.common.sqlite_connection import sqlite_connection


@dataclass(frozen=True)
class TargetPedigreeRunner:
    race_id: str
    horse_id: str
    race_date: str
    course_name: str
    surface: str
    distance: int
    horse_no: int
    horse_name: str | None
    sire_id: str | None
    sire_name: str | None
    broodmare_sire_id: str | None
    broodmare_sire_name: str | None


@dataclass(frozen=True)
class PedigreePastRun:
    race_id: str
    horse_id: str
    race_date: str
    course_name: str
    surface: str
    distance: int
    finish_position: int | None
    sire_name: str | None
    broodmare_sire_name: str | None


@dataclass(frozen=True)
class SavedPedigreeFeature:
    race_id: str
    horse_id: str
    horse_name: str | None
    horse_no: int | None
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


class PedigreeRepository:
    _NAME_BATCH_SIZE = 900

    def __init__(self, db_path: str | Path | None = None) -> None:
        self._db_path = db_path

    def list_target_runners_by_race_ids(self, race_ids: list[str]) -> list[TargetPedigreeRunner]:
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
              e.horse_no,
              h.horse_name,
              (
                SELECT p.ancestor_registration_number
                FROM pedigree_ancestors p
                WHERE p.horse_id = e.horse_id
                  AND p.ancestor_index = 1
              ) AS sire_id,
              COALESCE(
                h.sire_name,
                (
                  SELECT p.ancestor_name
                  FROM pedigree_ancestors p
                  WHERE p.horse_id = e.horse_id
                    AND p.ancestor_index = 1
                )
              ) AS sire_name,
              (
                SELECT p.ancestor_registration_number
                FROM pedigree_ancestors p
                WHERE p.horse_id = e.horse_id
                  AND p.ancestor_index = 3
              ) AS broodmare_sire_id,
              COALESCE(
                h.damsire_name,
                (
                  SELECT p.ancestor_name
                  FROM pedigree_ancestors p
                  WHERE p.horse_id = e.horse_id
                    AND p.ancestor_index = 3
                )
              ) AS broodmare_sire_name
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
            TargetPedigreeRunner(
                race_id=row["race_id"],
                horse_id=row["horse_id"],
                race_date=row["race_date"],
                course_name=row["course_name"],
                surface=row["surface"],
                distance=int(row["distance"]),
                horse_no=int(row["horse_no"]),
                horse_name=row["horse_name"],
                sire_id=row["sire_id"],
                sire_name=normalize_name(row["sire_name"]),
                broodmare_sire_id=row["broodmare_sire_id"],
                broodmare_sire_name=normalize_name(row["broodmare_sire_name"]),
            )
            for row in rows
        ]

    def load_past_runs_for_pedigree_names(
        self,
        sire_names: list[str],
        broodmare_sire_names: list[str],
        end_date: str,
    ) -> list[PedigreePastRun]:
        normalized_sires = sorted({name for name in sire_names if name})
        normalized_bms = sorted({name for name in broodmare_sire_names if name})
        if not normalized_sires and not normalized_bms:
            return []

        results: list[PedigreePastRun] = []
        sire_batches = chunked_names(normalized_sires, self._NAME_BATCH_SIZE) or [[]]
        bms_batches = chunked_names(normalized_bms, self._NAME_BATCH_SIZE) or [[]]

        with sqlite_connection(self._db_path) as connection:
            for sire_batch in sire_batches:
                for bms_batch in bms_batches:
                    conditions: list[str] = []
                    params: list[str] = []
                    if sire_batch:
                        sire_placeholders = ",".join(["?"] * len(sire_batch))
                        conditions.append(f"h.sire_name IN ({sire_placeholders})")
                        params.extend(sire_batch)
                    if bms_batch:
                        bms_placeholders = ",".join(["?"] * len(bms_batch))
                        conditions.append(f"h.damsire_name IN ({bms_placeholders})")
                        params.extend(bms_batch)
                    if not conditions:
                        continue
                    sql = f"""
                        SELECT
                          rs.race_id,
                          rs.horse_id,
                          r.date AS race_date,
                          r.course_name,
                          r.surface,
                          r.distance,
                          rs.finish_position,
                          COALESCE(h.sire_name, p1.ancestor_name) AS sire_name,
                          COALESCE(h.damsire_name, p3.ancestor_name) AS broodmare_sire_name
                        FROM results rs
                        INNER JOIN races r
                          ON r.race_id = rs.race_id
                        INNER JOIN horses h
                          ON h.horse_id = rs.horse_id
                        LEFT JOIN pedigree_ancestors p1
                          ON p1.horse_id = rs.horse_id
                         AND p1.ancestor_index = 1
                        LEFT JOIN pedigree_ancestors p3
                          ON p3.horse_id = rs.horse_id
                         AND p3.ancestor_index = 3
                        WHERE r.date < ?
                          AND ({' OR '.join(conditions)})
                        ORDER BY r.date, rs.race_id, rs.horse_id
                    """
                    rows = connection.execute(sql, [end_date, *params]).fetchall()
                    results.extend(
                        PedigreePastRun(
                            race_id=row["race_id"],
                            horse_id=row["horse_id"],
                            race_date=row["race_date"],
                            course_name=row["course_name"],
                            surface=row["surface"],
                            distance=int(row["distance"]),
                            finish_position=to_int(row["finish_position"]),
                            sire_name=normalize_name(row["sire_name"]),
                            broodmare_sire_name=normalize_name(row["broodmare_sire_name"]),
                        )
                        for row in rows
                    )
        return results

    def list_saved_features_by_race(self, race_id: str, feature_version: str) -> list[SavedPedigreeFeature]:
        with sqlite_connection(self._db_path) as connection:
            exists = connection.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'runner_feature_pedigree'"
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
                  f.sire_id,
                  f.sire_name,
                  f.broodmare_sire_id,
                  f.broodmare_sire_name,
                  f.sire_distance_fit_score,
                  f.sire_surface_fit_score,
                  f.sire_course_fit_score,
                  f.bms_distance_fit_score,
                  f.bms_surface_fit_score,
                  f.pedigree_condition_score,
                  f.sire_sample_count,
                  f.bms_sample_count,
                  f.similar_pedigree_runs,
                  f.pedigree_feature_confidence,
                  f.feature_version
                FROM runner_feature_pedigree f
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
            SavedPedigreeFeature(
                race_id=row["race_id"],
                horse_id=row["horse_id"],
                horse_name=row["horse_name"],
                horse_no=to_int(row["horse_no"]),
                sire_id=row["sire_id"],
                sire_name=row["sire_name"],
                broodmare_sire_id=row["broodmare_sire_id"],
                broodmare_sire_name=row["broodmare_sire_name"],
                sire_distance_fit_score=to_float(row["sire_distance_fit_score"]),
                sire_surface_fit_score=to_float(row["sire_surface_fit_score"]),
                sire_course_fit_score=to_float(row["sire_course_fit_score"]),
                bms_distance_fit_score=to_float(row["bms_distance_fit_score"]),
                bms_surface_fit_score=to_float(row["bms_surface_fit_score"]),
                pedigree_condition_score=to_float(row["pedigree_condition_score"]),
                sire_sample_count=int(row["sire_sample_count"]),
                bms_sample_count=int(row["bms_sample_count"]),
                similar_pedigree_runs=int(row["similar_pedigree_runs"]),
                pedigree_feature_confidence=float(row["pedigree_feature_confidence"]),
                feature_version=row["feature_version"],
            )
            for row in rows
        ]


def chunked_names(items: list[str], chunk_size: int) -> list[list[str]]:
    if not items:
        return []
    return [items[index : index + chunk_size] for index in range(0, len(items), chunk_size)]


def normalize_name(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def to_int(value: object) -> int | None:
    return None if value is None else int(value)


def to_float(value: object) -> float | None:
    return None if value is None else float(value)
