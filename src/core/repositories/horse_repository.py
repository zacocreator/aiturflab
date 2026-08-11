from __future__ import annotations

import sqlite3
from pathlib import Path

from src.common.sqlite_connection import sqlite_connection
from src.core.repositories.models import Horse, PedigreeAncestor


class HorseRepository:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self._db_path = db_path

    def get_horse(self, horse_id: str) -> Horse | None:
        sql = """
            SELECT
              horse_id,
              horse_name,
              sex,
              birth_year,
              trainer_name,
              owner_name,
              breeder_name,
              sire_name,
              dam_name,
              damsire_name
            FROM horses
            WHERE horse_id = ?
        """
        with sqlite_connection(self._db_path) as connection:
            row = connection.execute(sql, [horse_id]).fetchone()
        return None if row is None else self._map_horse(row)

    def list_pedigree_ancestors(self, horse_id: str) -> list[PedigreeAncestor]:
        sql = """
            SELECT
              horse_id,
              ancestor_index,
              ancestor_registration_number,
              ancestor_name
            FROM pedigree_ancestors
            WHERE horse_id = ?
            ORDER BY ancestor_index
        """
        with sqlite_connection(self._db_path) as connection:
            rows = connection.execute(sql, [horse_id]).fetchall()
        return [self._map_pedigree_ancestor(row) for row in rows]

    @staticmethod
    def _map_horse(row: sqlite3.Row) -> Horse:
        return Horse(
            horse_id=row["horse_id"],
            horse_name=row["horse_name"],
            sex=row["sex"],
            birth_year=row["birth_year"],
            trainer_name=row["trainer_name"],
            owner_name=row["owner_name"],
            breeder_name=row["breeder_name"],
            sire_name=row["sire_name"],
            dam_name=row["dam_name"],
            damsire_name=row["damsire_name"],
        )

    @staticmethod
    def _map_pedigree_ancestor(row: sqlite3.Row) -> PedigreeAncestor:
        return PedigreeAncestor(
            horse_id=row["horse_id"],
            ancestor_index=row["ancestor_index"],
            ancestor_registration_number=row["ancestor_registration_number"],
            ancestor_name=row["ancestor_name"],
        )

