from __future__ import annotations

import sqlite3
from pathlib import Path

from src.common.sqlite_connection import sqlite_connection
from src.core.repositories.models import Race


class RaceRepository:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self._db_path = db_path

    def list_races(self, start_date: str, end_date: str, limit: int | None = None) -> list[Race]:
        sql = """
            SELECT
              race_id,
              date,
              course_code,
              course_name,
              race_no,
              race_name,
              distance,
              surface,
              turn,
              weather,
              track_condition,
              class_name,
              post_time,
              field_size
            FROM races
            WHERE date BETWEEN ? AND ?
            ORDER BY date, course_code, race_no
        """
        params: list[object] = [start_date, end_date]
        if limit is not None:
            sql += " LIMIT ?"
            params.append(limit)

        with sqlite_connection(self._db_path) as connection:
            rows = connection.execute(sql, params).fetchall()
        return [self._map_race(row) for row in rows]

    def get_race(self, race_id: str) -> Race | None:
        sql = """
            SELECT
              race_id,
              date,
              course_code,
              course_name,
              race_no,
              race_name,
              distance,
              surface,
              turn,
              weather,
              track_condition,
              class_name,
              post_time,
              field_size
            FROM races
            WHERE race_id = ?
        """
        with sqlite_connection(self._db_path) as connection:
            row = connection.execute(sql, [race_id]).fetchone()
        return None if row is None else self._map_race(row)

    @staticmethod
    def _map_race(row: sqlite3.Row) -> Race:
        return Race(
            race_id=row["race_id"],
            date=row["date"],
            course_code=row["course_code"],
            course_name=row["course_name"],
            race_no=row["race_no"],
            race_name=row["race_name"],
            distance=row["distance"],
            surface=row["surface"],
            turn=row["turn"],
            weather=row["weather"],
            track_condition=row["track_condition"],
            class_name=row["class_name"],
            post_time=row["post_time"],
            field_size=row["field_size"],
        )

