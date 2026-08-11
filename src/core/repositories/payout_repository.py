from __future__ import annotations

import sqlite3
from pathlib import Path

from src.common.sqlite_connection import sqlite_connection
from src.core.repositories.models import Payout


class PayoutRepository:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self._db_path = db_path

    def list_payouts_by_race(self, race_id: str) -> list[Payout]:
        sql = """
            SELECT
              bet_type,
              race_id,
              selection_key,
              payout
            FROM payouts
            WHERE race_id = ?
            ORDER BY bet_type, selection_key
        """
        with sqlite_connection(self._db_path) as connection:
            rows = connection.execute(sql, [race_id]).fetchall()
        return [self._map_payout(row) for row in rows]

    @staticmethod
    def _map_payout(row: sqlite3.Row) -> Payout:
        return Payout(
            bet_type=row["bet_type"],
            race_id=row["race_id"],
            selection_key=row["selection_key"],
            payout=row["payout"],
        )

