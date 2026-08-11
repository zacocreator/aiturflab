from __future__ import annotations

import sqlite3
from pathlib import Path

from src.common.sqlite_connection import sqlite_connection
from src.core.repositories.models import RacecardEntry, RacecardSnapshot


class RacecardRepository:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self._db_path = db_path

    def has_racecard_tables(self) -> bool:
        with sqlite_connection(self._db_path) as connection:
            row = connection.execute(
                """
                SELECT COUNT(*) AS count
                FROM sqlite_master
                WHERE type = 'table'
                  AND name IN ('racecard_snapshots', 'racecard_entries')
                """
            ).fetchone()
        return int(row["count"] or 0) == 2

    def get_latest_snapshot(self, race_id: str, status: str = "active") -> RacecardSnapshot | None:
        if not self.has_racecard_tables():
            return None

        with sqlite_connection(self._db_path) as connection:
            row = connection.execute(
                """
                SELECT
                  snapshot_id,
                  race_id,
                  source_dataspec,
                  source_record_types,
                  captured_at,
                  jv_from_time,
                  jv_option,
                  status,
                  entry_count,
                  note
                FROM racecard_snapshots
                WHERE race_id = ?
                  AND status = ?
                ORDER BY captured_at DESC, updated_at DESC
                LIMIT 1
                """,
                [race_id, status],
            ).fetchone()
        return None if row is None else self._map_snapshot(row)

    def list_entries(self, snapshot_id: str) -> list[RacecardEntry]:
        with sqlite_connection(self._db_path) as connection:
            rows = connection.execute(
                """
                SELECT
                  snapshot_id,
                  race_id,
                  horse_id,
                  frame_no,
                  horse_no,
                  horse_name,
                  jockey_name,
                  jockey_code,
                  trainer_name,
                  trainer_code,
                  age,
                  sex_code,
                  carried_weight,
                  apprentice_code,
                  blinkers,
                  running_style_code,
                  entry_status,
                  raw_status,
                  mining_prediction_time,
                  mining_prediction_rank,
                  mining_prediction_confidence_plus,
                  mining_prediction_confidence_minus,
                  source_fetched_at
                FROM racecard_entries
                WHERE snapshot_id = ?
                ORDER BY horse_no
                """,
                [snapshot_id],
            ).fetchall()
        return [self._map_entry(row) for row in rows]

    def list_latest_entries_by_race(self, race_id: str, status: str = "active") -> tuple[RacecardSnapshot, list[RacecardEntry]] | None:
        snapshot = self.get_latest_snapshot(race_id, status=status)
        if snapshot is None:
            return None
        return snapshot, self.list_entries(snapshot.snapshot_id)

    @staticmethod
    def _map_snapshot(row: sqlite3.Row) -> RacecardSnapshot:
        return RacecardSnapshot(
            snapshot_id=row["snapshot_id"],
            race_id=row["race_id"],
            source_dataspec=row["source_dataspec"],
            source_record_types=row["source_record_types"],
            captured_at=row["captured_at"],
            jv_from_time=row["jv_from_time"],
            jv_option=row["jv_option"],
            status=row["status"],
            entry_count=row["entry_count"],
            note=row["note"],
        )

    @staticmethod
    def _map_entry(row: sqlite3.Row) -> RacecardEntry:
        return RacecardEntry(
            snapshot_id=row["snapshot_id"],
            race_id=row["race_id"],
            horse_id=row["horse_id"],
            frame_no=row["frame_no"],
            horse_no=row["horse_no"],
            horse_name=row["horse_name"],
            jockey_name=row["jockey_name"],
            jockey_code=row["jockey_code"],
            trainer_name=row["trainer_name"],
            trainer_code=row["trainer_code"],
            age=row["age"],
            sex_code=row["sex_code"],
            carried_weight=row["carried_weight"],
            apprentice_code=row["apprentice_code"],
            blinkers=row["blinkers"],
            running_style_code=row["running_style_code"],
            entry_status=row["entry_status"],
            raw_status=row["raw_status"],
            mining_prediction_time=row["mining_prediction_time"],
            mining_prediction_rank=row["mining_prediction_rank"],
            mining_prediction_confidence_plus=row["mining_prediction_confidence_plus"],
            mining_prediction_confidence_minus=row["mining_prediction_confidence_minus"],
            source_fetched_at=row["source_fetched_at"],
        )
