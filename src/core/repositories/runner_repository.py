from __future__ import annotations

import sqlite3
from pathlib import Path

from src.common.sqlite_connection import sqlite_connection
from src.core.repositories.models import RaceRunner


class RunnerRepository:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self._db_path = db_path

    def list_runners_by_race(self, race_id: str) -> list[RaceRunner]:
        sql = """
            SELECT
              e.race_id,
              e.horse_id,
              h.horse_name,
              e.frame_no,
              e.horse_no,
              e.jockey_name,
              e.jockey_code,
              e.trainer_name,
              e.trainer_code,
              e.age,
              e.sex_code,
              e.carried_weight,
              e.body_weight,
              e.body_weight_diff,
              e.apprentice_code,
              e.blinkers,
              e.running_style_code,
              e.mining_prediction_time,
              e.mining_prediction_rank,
              e.mining_prediction_confidence_plus,
              e.mining_prediction_confidence_minus,
              e.status,
              r.finish_position,
              r.finish_time,
              r.margin,
              r.corner_order,
              r.last3f,
              r.popularity,
              r.win_odds,
              r.payout_status
            FROM entries e
            LEFT JOIN results r
              ON r.race_id = e.race_id
             AND r.horse_id = e.horse_id
            LEFT JOIN horses h
              ON h.horse_id = e.horse_id
            WHERE e.race_id = ?
            ORDER BY e.horse_no
        """
        with sqlite_connection(self._db_path) as connection:
            rows = connection.execute(sql, [race_id]).fetchall()
        return [self._map_runner(row) for row in rows]

    @staticmethod
    def _map_runner(row: sqlite3.Row) -> RaceRunner:
        return RaceRunner(
            race_id=row["race_id"],
            horse_id=row["horse_id"],
            horse_name=row["horse_name"],
            frame_no=row["frame_no"],
            horse_no=row["horse_no"],
            jockey_name=row["jockey_name"],
            jockey_code=row["jockey_code"],
            trainer_name=row["trainer_name"],
            trainer_code=row["trainer_code"],
            age=row["age"],
            sex_code=row["sex_code"],
            carried_weight=row["carried_weight"],
            body_weight=row["body_weight"],
            body_weight_diff=row["body_weight_diff"],
            apprentice_code=row["apprentice_code"],
            blinkers=row["blinkers"],
            running_style_code=row["running_style_code"],
            mining_prediction_time=row["mining_prediction_time"],
            mining_prediction_rank=row["mining_prediction_rank"],
            mining_prediction_confidence_plus=row["mining_prediction_confidence_plus"],
            mining_prediction_confidence_minus=row["mining_prediction_confidence_minus"],
            status=row["status"],
            finish_position=row["finish_position"],
            finish_time=row["finish_time"],
            margin=row["margin"],
            corner_order=row["corner_order"],
            last3f=row["last3f"],
            popularity=row["popularity"],
            win_odds=row["win_odds"],
            payout_status=row["payout_status"],
        )

