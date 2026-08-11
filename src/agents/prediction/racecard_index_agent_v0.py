from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.agents.prediction.index_agent_v0 import IndexAgentV0Preview, RunnerInput
from src.agents.prediction.specialist_opinion import HONMEI_MARK, RENBAN_MARK, TAIKOU_MARK
from src.common.sqlite_connection import sqlite_connection
from src.features.time_index.runner_feature_generator import (
    PastRun,
    build_runner_feature_row,
    select_prior_runs,
)


@dataclass(frozen=True)
class RacecardTarget:
    snapshot_id: str
    race_id: str
    race_date: str
    course_name: str
    race_no: int
    race_name: str
    surface: str
    distance: int
    horse_id: str
    horse_name: str | None
    horse_no: int


class RacecardIndexAgentV0Preview:
    """Build index-agent preview from racecard entries without post-race results."""

    def __init__(self, racecard_db_path: str | Path, feature_db_path: str | Path | None = None) -> None:
        self._racecard_db_path = racecard_db_path
        self._feature_db_path = feature_db_path or racecard_db_path

    def run_preview(
        self,
        race_id: str,
        feature_version: str,
        snapshot_status: str = "active",
    ) -> dict[str, Any]:
        targets = self._load_racecard_targets(race_id, snapshot_status=snapshot_status)
        if not targets:
            return {
                "race_id": race_id,
                "feature_version": feature_version,
                "snapshot_status": snapshot_status,
                "target_runner_count": 0,
                "output_runner_count": 0,
                "error": "racecard snapshot not found",
            }

        horse_ids = [target.horse_id for target in targets]
        past_runs_by_horse = self._load_past_runs(horse_ids, feature_version)
        latest_win_odds = self._load_latest_win_odds(race_id)
        popularity_by_horse_no = build_popularity_by_horse_no(latest_win_odds)
        market_data_available = bool(latest_win_odds)

        computed_rows: list[RunnerInput] = []
        for target in targets:
            prior_runs = select_prior_runs(
                past_runs_by_horse.get(target.horse_id, []),
                target.race_date,
                target.race_id,
            )
            feature = build_runner_feature_row(
                race_id=target.race_id,
                horse_id=target.horse_id,
                target_date=target.race_date,
                target_course_name=target.course_name,
                target_surface=target.surface,
                target_distance=target.distance,
                prior_runs=prior_runs,
                feature_version=feature_version,
                computed_at="preview",
            )
            computed_rows.append(
                RunnerInput(
                    race_id=target.race_id,
                    race_date=target.race_date,
                    course_name=target.course_name,
                    race_no=target.race_no,
                    race_name=target.race_name,
                    horse_id=target.horse_id,
                    horse_name=target.horse_name,
                    horse_no=target.horse_no,
                    recent_n_runs=feature.recent_n_runs,
                    recent_3_mean=feature.recent_3_mean,
                    recent_5_mean=feature.recent_5_mean,
                    last_time_index_score=feature.last_time_index_score,
                    time_index_trend=feature.time_index_trend,
                    days_since_last_race=feature.days_since_last_race,
                    feature_confidence=feature.feature_confidence,
                    popularity=popularity_by_horse_no.get(target.horse_no),
                    win_odds=latest_win_odds.get(target.horse_no),
                    finish_position=None,
                )
            )

        base_agent = IndexAgentV0Preview(self._feature_db_path)
        predictions_by_race = base_agent._build_race_predictions(computed_rows)
        predictions = predictions_by_race.get(race_id, [])
        if not market_data_available:
            self._disable_market_dependent_outputs(predictions)

        marked = [
            {
                "mark": runner.mark,
                "horse_no": runner.horse_no,
                "horse_id": runner.horse_id,
                "horse_name": runner.horse_name,
                "strength_rank": runner.strength_rank,
                "strength_score": runner.strength_score,
                "value_rank": runner.value_rank,
                "value_score": runner.value_score,
                "recent_n_runs": runner.recent_n_runs,
                "recent_5_mean": runner.recent_5_mean,
                "last_time_index_score": runner.last_time_index_score,
                "feature_confidence": runner.feature_confidence,
                "days_since_last_race": runner.days_since_last_race,
                "popularity": runner.popularity,
                "win_odds": runner.win_odds,
            }
            for runner in sorted(predictions, key=lambda item: (item.strength_rank, item.horse_no))
            if runner.mark is not None
        ]

        race = targets[0]
        return {
            "race_id": race.race_id,
            "snapshot_id": race.snapshot_id,
            "race_date": race.race_date,
            "course_name": race.course_name,
            "race_no": race.race_no,
            "race_name": race.race_name,
            "surface": race.surface,
            "distance": race.distance,
            "feature_version": feature_version,
            "market_data_available": market_data_available,
            "value_score_policy": "enabled_from_odds_snapshots" if market_data_available else "disabled_without_pre_race_odds",
            "target_runner_count": len(targets),
            "output_runner_count": len(predictions),
            "past_run_available_count": sum(1 for runner in predictions if runner.recent_n_runs > 0),
            "low_confidence_count": sum(1 for runner in predictions if runner.feature_confidence < 0.6),
            "marked": marked,
            "all_runners": [
                {
                    "horse_no": runner.horse_no,
                    "horse_id": runner.horse_id,
                    "horse_name": runner.horse_name,
                    "rank": runner.strength_rank,
                    "raw_score": runner.strength_score,
                    "strength_rank": runner.strength_rank,
                    "strength_score": runner.strength_score,
                    "value_rank": runner.value_rank,
                    "value_score": runner.value_score,
                    "recent_n_runs": runner.recent_n_runs,
                    "recent_5_mean": runner.recent_5_mean,
                    "last_time_index_score": runner.last_time_index_score,
                    "days_since_last_race": runner.days_since_last_race,
                    "feature_confidence": runner.feature_confidence,
                    "confidence": runner.feature_confidence,
                    "popularity": runner.popularity,
                    "win_odds": runner.win_odds,
                    "mark": runner.mark,
                }
                for runner in sorted(predictions, key=lambda item: item.horse_no)
            ],
        }

    @staticmethod
    def _disable_market_dependent_outputs(predictions: list[Any]) -> None:
        for runner in predictions:
            runner.value_score = 0.0
            runner.value_rank = 0
            runner.danger_flag = False
            runner.mark = None

        for runner in sorted(predictions, key=lambda item: (item.strength_rank, item.horse_no)):
            if runner.strength_rank == 1 and runner.feature_confidence >= 0.6:
                runner.mark = HONMEI_MARK
            elif runner.strength_rank == 2 and runner.feature_confidence >= 0.6:
                runner.mark = TAIKOU_MARK
            elif runner.strength_rank <= 5 and runner.feature_confidence >= 0.4:
                runner.mark = RENBAN_MARK

    def _load_racecard_targets(self, race_id: str, snapshot_status: str) -> list[RacecardTarget]:
        with sqlite_connection(self._racecard_db_path) as connection:
            rows = connection.execute(
                """
                WITH latest_snapshot AS (
                  SELECT snapshot_id
                  FROM racecard_snapshots
                  WHERE race_id = ?
                    AND status = ?
                  ORDER BY captured_at DESC, updated_at DESC
                  LIMIT 1
                )
                SELECT
                  s.snapshot_id,
                  r.race_id,
                  r.date AS race_date,
                  r.course_name,
                  r.race_no,
                  r.race_name,
                  r.surface,
                  r.distance,
                  e.horse_id,
                  e.horse_name,
                  e.horse_no
                FROM latest_snapshot ls
                INNER JOIN racecard_snapshots s
                  ON s.snapshot_id = ls.snapshot_id
                INNER JOIN racecard_entries e
                  ON e.snapshot_id = s.snapshot_id
                INNER JOIN races r
                  ON r.race_id = e.race_id
                WHERE e.entry_status <> 'excluded'
                ORDER BY e.horse_no
                """,
                [race_id, snapshot_status],
            ).fetchall()

        return [
            RacecardTarget(
                snapshot_id=row["snapshot_id"],
                race_id=row["race_id"],
                race_date=row["race_date"],
                course_name=row["course_name"],
                race_no=int(row["race_no"]),
                race_name=row["race_name"],
                surface=row["surface"],
                distance=int(row["distance"]),
                horse_id=row["horse_id"],
                horse_name=row["horse_name"],
                horse_no=int(row["horse_no"]),
            )
            for row in rows
        ]

    def _load_past_runs(
        self,
        horse_ids: list[str],
        feature_version: str,
    ) -> dict[str, list[PastRun]]:
        if not horse_ids:
            return {}

        placeholders = ",".join(["?"] * len(horse_ids))
        sql = f"""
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
              AND s.horse_id IN ({placeholders})
            ORDER BY s.horse_id, r.date, s.race_id
        """
        with sqlite_connection(self._feature_db_path) as connection:
            rows = connection.execute(sql, [feature_version, *horse_ids]).fetchall()

        result: dict[str, list[PastRun]] = {}
        for row in rows:
            if row["time_index_score"] is None:
                continue
            result.setdefault(row["horse_id"], []).append(
                PastRun(
                    race_id=row["race_id"],
                    race_date=row["race_date"],
                    course_name=row["course_name"],
                    surface=row["surface"],
                    distance=int(row["distance"]),
                    time_index_score=float(row["time_index_score"]),
                    time_index_confidence=0.0
                    if row["time_index_confidence"] is None
                    else float(row["time_index_confidence"]),
                )
            )
        return result

    def _load_latest_win_odds(self, race_id: str) -> dict[int, float]:
        with sqlite_connection(self._racecard_db_path) as connection:
            exists = connection.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'odds_snapshots'"
            ).fetchone()[0]
            if not exists:
                return {}

            rows = connection.execute(
                """
                WITH latest AS (
                  SELECT MAX(captured_at) AS captured_at
                  FROM odds_snapshots
                  WHERE race_id = ?
                    AND bet_type = 'WIN'
                    AND win_odds IS NOT NULL
                )
                SELECT selection_key, win_odds
                FROM odds_snapshots
                WHERE race_id = ?
                  AND bet_type = 'WIN'
                  AND captured_at = (SELECT captured_at FROM latest)
                  AND win_odds IS NOT NULL
                """,
                [race_id, race_id],
            ).fetchall()

        result: dict[int, float] = {}
        for row in rows:
            try:
                horse_no = int(str(row["selection_key"]).strip())
            except ValueError:
                continue
            result[horse_no] = float(row["win_odds"])
        return result


def build_popularity_by_horse_no(win_odds_by_horse_no: dict[int, float]) -> dict[int, int]:
    ordered = sorted(win_odds_by_horse_no.items(), key=lambda item: (item[1], item[0]))
    return {horse_no: rank for rank, (horse_no, _) in enumerate(ordered, start=1)}
