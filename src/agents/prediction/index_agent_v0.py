from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from src.common.sqlite_connection import sqlite_connection
from src.agents.prediction.schema import (
    AGENT_PREDICTIONS_DDL,
    AGENT_SCORES_DDL,
    PREDICTION_AGENTS_DDL,
    PREDICTION_INDEXES_DDL,
    PREDICTION_RUNS_DDL,
)


AGENT_ID = "index_agent_v0"
AGENT_NAME = "Index Agent v0"
PREDICTION_VERSION = "prediction_v0.1.0"


@dataclass(frozen=True)
class RunnerInput:
    race_id: str
    race_date: str
    course_name: str
    race_no: int
    race_name: str
    horse_id: str
    horse_name: str | None
    horse_no: int
    recent_n_runs: int
    recent_3_mean: float | None
    recent_5_mean: float | None
    last_time_index_score: float | None
    time_index_trend: float | None
    days_since_last_race: int | None
    feature_confidence: float
    popularity: int | None
    win_odds: float | None
    finish_position: int | None


@dataclass
class RunnerPrediction:
    race_id: str
    race_date: str
    course_name: str
    race_no: int
    race_name: str
    horse_id: str
    horse_name: str | None
    horse_no: int
    recent_n_runs: int
    recent_3_mean: float | None
    recent_5_mean: float | None
    last_time_index_score: float | None
    time_index_trend: float | None
    days_since_last_race: int | None
    feature_confidence: float
    popularity: int | None
    win_odds: float | None
    finish_position: int | None
    popularity_rank: int | None
    strength_score: float
    strength_rank: int
    value_score: float
    value_rank: int
    mark: str | None
    danger_flag: bool


class IndexAgentV0Preview:
    def __init__(self, db_path: str | Path) -> None:
        self._db_path = db_path

    def run_preview(
        self,
        start_date: str,
        end_date: str,
        feature_version: str,
    ) -> dict[str, Any]:
        runners = self._load_target_rows(start_date, end_date, feature_version)
        races = self._build_race_predictions(runners)
        payout_map = self._load_payout_map(races.keys())

        flattened = [runner for race_runners in races.values() for runner in race_runners]
        strength_top1 = [runner for runner in flattened if runner.strength_rank == 1]
        value_top1 = [runner for runner in flattened if runner.value_rank == 1]
        mark_main = [runner for runner in flattened if runner.mark == "◎"]
        mark_second = [runner for runner in flattened if runner.mark == "○"]
        mark_value = [runner for runner in flattened if runner.mark == "▲"]
        mark_delta = [runner for runner in flattened if runner.mark == "△"]
        mark_star = [runner for runner in flattened if runner.mark == "☆"]
        danger = [runner for runner in flattened if runner.danger_flag]

        sample_races = []
        for race_id in sorted(races.keys())[:5]:
            race_runners = sorted(
                races[race_id],
                key=lambda runner: (runner.strength_rank, runner.value_rank, runner.horse_no),
            )
            first = race_runners[0]
            sample_races.append(
                {
                    "race_id": race_id,
                    "date": first.race_date,
                    "course_name": first.course_name,
                    "race_no": first.race_no,
                    "race_name": first.race_name,
                    "runners": [
                        {
                            "horse_no": runner.horse_no,
                            "horse_name": runner.horse_name,
                            "mark": runner.mark,
                            "danger_flag": runner.danger_flag,
                            "strength_rank": runner.strength_rank,
                            "strength_score": runner.strength_score,
                            "value_rank": runner.value_rank,
                            "value_score": runner.value_score,
                            "popularity": runner.popularity,
                            "win_odds": runner.win_odds,
                            "finish_position": runner.finish_position,
                        }
                        for runner in race_runners
                        if runner.mark is not None or runner.danger_flag
                    ],
                }
            )

        return {
            "db_path": str(self._db_path),
            "start_date": start_date,
            "end_date": end_date,
            "feature_version": feature_version,
            "target_race_count": len(races),
            "output_runner_count": len(flattened),
            "strength_rank_1": self._build_roi_summary(strength_top1, payout_map),
            "value_rank_1": self._build_roi_summary(value_top1, payout_map),
            "mark_main": self._build_roi_summary(mark_main, payout_map),
            "mark_second": self._build_roi_summary(mark_second, payout_map),
            "mark_value": self._build_roi_summary(mark_value, payout_map),
            "mark_delta": self._build_roi_summary(mark_delta, payout_map),
            "mark_star": self._build_roi_summary(mark_star, payout_map),
            "danger_flag": self._build_danger_summary(danger),
            "sample_races": sample_races,
        }

    def ensure_prediction_schema(self) -> None:
        now = utc_now()
        with sqlite_connection(self._db_path) as connection:
            connection.execute(PREDICTION_RUNS_DDL)
            connection.execute(PREDICTION_AGENTS_DDL)
            connection.execute(AGENT_SCORES_DDL)
            connection.execute(AGENT_PREDICTIONS_DDL)
            self._ensure_agent_predictions_metadata_column(connection)
            for ddl in PREDICTION_INDEXES_DDL:
                connection.execute(ddl)
            connection.execute(
                """
                INSERT INTO prediction_agents (
                  agent_id, agent_name, agent_type, description, enabled, display_order, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(agent_id) DO UPDATE SET
                  agent_name=excluded.agent_name,
                  agent_type=excluded.agent_type,
                  description=excluded.description,
                  enabled=excluded.enabled,
                  display_order=excluded.display_order,
                  updated_at=excluded.updated_at
                """,
                [
                    AGENT_ID,
                    AGENT_NAME,
                    "index",
                    "Rule-based Time Index preview/save agent.",
                    1,
                    1,
                    now,
                    now,
                ],
            )
            connection.commit()

    @staticmethod
    def _ensure_agent_predictions_metadata_column(connection: Any) -> None:
        columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(agent_predictions)").fetchall()
        }
        if "metadata_json" not in columns:
            connection.execute("ALTER TABLE agent_predictions ADD COLUMN metadata_json TEXT NULL")

    def run_and_save(
        self,
        start_date: str,
        end_date: str,
        feature_version: str,
        prediction_run_id: str | None = None,
    ) -> dict[str, Any]:
        self.ensure_prediction_schema()
        summary = self.run_preview(start_date, end_date, feature_version)
        prediction_run_id = prediction_run_id or build_prediction_run_id(start_date, end_date)
        now = utc_now()

        runners = self._load_saved_rows(start_date, end_date, feature_version)
        target_race_ids: set[str] = set()
        for runner in runners:
            target_race_ids.add(runner.race_id)

        runners_by_race: dict[str, list[RunnerPrediction]] = {}
        for runner in runners:
            runners_by_race.setdefault(runner.race_id, []).append(runner)

        score_payloads: list[tuple[Any, ...]] = []
        prediction_payloads: list[tuple[Any, ...]] = []
        for race_id, race_runners in runners_by_race.items():
            normalization = build_normalized_score_map(race_runners)
            for runner in race_runners:
                confidence = round(build_prediction_confidence(runner), 3)
                summary_text, positives, negatives = build_prediction_texts(runner)
                metadata_json = build_metadata_json(
                    runner=runner,
                    normalized_score=normalization[runner.horse_id],
                )
                score_payloads.append(
                    (
                        prediction_run_id,
                        runner.race_id,
                        runner.horse_id,
                        AGENT_ID,
                        runner.strength_score,
                        normalization[runner.horse_id],
                        runner.strength_rank,
                        confidence,
                        PREDICTION_VERSION,
                        feature_version,
                        now,
                        now,
                    )
                )
                prediction_payloads.append(
                    (
                        prediction_run_id,
                        runner.race_id,
                        runner.horse_id,
                        AGENT_ID,
                        runner.mark,
                        runner.strength_rank,
                        summary_text,
                        metadata_json,
                        positives,
                        negatives,
                        1 if runner.mark in {"◎", "○", "▲"} else 0,
                        1 if runner.mark == "☆" else 0,
                        0,
                        confidence,
                        PREDICTION_VERSION,
                        feature_version,
                        now,
                        now,
                    )
                )

        with sqlite_connection(self._db_path) as connection:
            connection.execute(
                """
                INSERT INTO prediction_runs (
                  prediction_run_id, race_id, prediction_version, feature_version, run_mode, status,
                  started_at, finished_at, error_message, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(prediction_run_id) DO UPDATE SET
                  prediction_version=excluded.prediction_version,
                  feature_version=excluded.feature_version,
                  run_mode=excluded.run_mode,
                  status=excluded.status,
                  started_at=excluded.started_at,
                  finished_at=excluded.finished_at,
                  error_message=excluded.error_message,
                  updated_at=excluded.updated_at
                """,
                [
                    prediction_run_id,
                    None,
                    PREDICTION_VERSION,
                    feature_version,
                    "manual_preview_save",
                    "running",
                    now,
                    None,
                    None,
                    now,
                    now,
                ],
            )
            connection.execute("DELETE FROM agent_scores WHERE prediction_run_id = ?", [prediction_run_id])
            connection.execute("DELETE FROM agent_predictions WHERE prediction_run_id = ?", [prediction_run_id])
            connection.executemany(
                """
                INSERT INTO agent_scores (
                  prediction_run_id, race_id, horse_id, agent_id, raw_score, normalized_score, rank,
                  confidence, score_version, feature_version, generated_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                score_payloads,
            )
            connection.executemany(
                """
                INSERT INTO agent_predictions (
                  prediction_run_id, race_id, horse_id, agent_id, mark, predicted_rank, evaluation_summary,
                  metadata_json, positive_reasons, negative_reasons, recommended_flag, hidden_pick_flag, eliminate_flag,
                  confidence, prediction_version, feature_version, generated_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                prediction_payloads,
            )
            connection.execute(
                """
                UPDATE prediction_runs
                SET status = ?, finished_at = ?, updated_at = ?
                WHERE prediction_run_id = ?
                """,
                ["succeeded", now, now, prediction_run_id],
            )
            connection.commit()

        saved_summary = self._build_saved_summary(
            prediction_run_id=prediction_run_id,
            target_race_ids=sorted(target_race_ids),
        )
        summary["prediction_run_id"] = prediction_run_id
        summary["saved"] = saved_summary
        return summary

    def _load_target_rows(
        self,
        start_date: str,
        end_date: str,
        feature_version: str,
    ) -> list[RunnerInput]:
        sql = """
            WITH target_races AS (
              SELECT DISTINCT r.race_id
              FROM races r
              INNER JOIN payouts p
                ON p.race_id = r.race_id
              WHERE r.date BETWEEN ? AND ?
            )
            SELECT
              rf.race_id,
              r.date AS race_date,
              r.course_name,
              r.race_no,
              r.race_name,
              rf.horse_id,
              h.horse_name,
              e.horse_no,
              rf.recent_n_runs,
              rf.recent_3_mean,
              rf.recent_5_mean,
              rf.last_time_index_score,
              rf.time_index_trend,
              rf.days_since_last_race,
              rf.feature_confidence,
              rs.popularity,
              rs.win_odds,
              rs.finish_position
            FROM runner_feature_time_index rf
            INNER JOIN target_races tr
              ON tr.race_id = rf.race_id
            INNER JOIN races r
              ON r.race_id = rf.race_id
            INNER JOIN entries e
              ON e.race_id = rf.race_id
             AND e.horse_id = rf.horse_id
            INNER JOIN results rs
              ON rs.race_id = rf.race_id
             AND rs.horse_id = rf.horse_id
            LEFT JOIN horses h
              ON h.horse_id = rf.horse_id
            WHERE rf.feature_version = ?
            ORDER BY r.date, rf.race_id, e.horse_no
        """
        with sqlite_connection(self._db_path) as connection:
            rows = connection.execute(sql, [start_date, end_date, feature_version]).fetchall()
        return [
            RunnerInput(
                race_id=row["race_id"],
                race_date=row["race_date"],
                course_name=row["course_name"],
                race_no=int(row["race_no"]),
                race_name=row["race_name"],
                horse_id=row["horse_id"],
                horse_name=row["horse_name"],
                horse_no=int(row["horse_no"]),
                recent_n_runs=int(row["recent_n_runs"]),
                recent_3_mean=to_float(row["recent_3_mean"]),
                recent_5_mean=to_float(row["recent_5_mean"]),
                last_time_index_score=to_float(row["last_time_index_score"]),
                time_index_trend=to_float(row["time_index_trend"]),
                days_since_last_race=to_int(row["days_since_last_race"]),
                feature_confidence=float(row["feature_confidence"]),
                popularity=to_int(row["popularity"]),
                win_odds=to_float(row["win_odds"]),
                finish_position=to_int(row["finish_position"]),
            )
            for row in rows
        ]

    def _load_payout_map(self, race_ids: Any) -> dict[tuple[str, str, str], int]:
        race_id_list = list(race_ids)
        if not race_id_list:
            return {}

        placeholders = ",".join(["?"] * len(race_id_list))
        sql = f"""
            SELECT race_id, bet_type, selection_key, payout
            FROM payouts
            WHERE race_id IN ({placeholders})
              AND bet_type IN ('WIN', 'PLACE')
        """
        with sqlite_connection(self._db_path) as connection:
            rows = connection.execute(sql, race_id_list).fetchall()

        return {
            (row["race_id"], row["bet_type"], row["selection_key"]): int(row["payout"])
            for row in rows
        }

    def _load_saved_rows(
        self,
        start_date: str,
        end_date: str,
        feature_version: str,
    ) -> list[RunnerPrediction]:
        return [
            runner
            for race_runners in self._build_race_predictions(
                self._load_target_rows(start_date, end_date, feature_version)
            ).values()
            for runner in race_runners
        ]

    def _build_race_predictions(self, runners: list[RunnerInput]) -> dict[str, list[RunnerPrediction]]:
        race_map: dict[str, list[RunnerInput]] = {}
        for runner in runners:
            race_map.setdefault(runner.race_id, []).append(runner)

        predictions: dict[str, list[RunnerPrediction]] = {}
        for race_id, race_runners in race_map.items():
            race_predictions = [self._build_prediction(row) for row in race_runners]

            popularity_order = sorted(
                race_predictions,
                key=lambda runner: (
                    runner.popularity if runner.popularity is not None else 999,
                    runner.win_odds if runner.win_odds is not None else 9999.0,
                    runner.horse_no,
                ),
            )
            for rank, runner in enumerate(popularity_order, start=1):
                runner.popularity_rank = rank

            strength_order = sorted(
                race_predictions,
                key=lambda runner: (-runner.strength_score, runner.horse_no),
            )
            for rank, runner in enumerate(strength_order, start=1):
                runner.strength_rank = rank

            field_size = len(race_predictions)
            strength_cutoff_rank = max(5, ceil_div(field_size * 4, 10))
            strength_scores_desc = sorted((runner.strength_score for runner in race_predictions), reverse=True)
            strength_floor_score = strength_scores_desc[strength_cutoff_rank - 1]
            recent_5_values = sorted(
                [runner.recent_5_mean for runner in race_predictions if runner.recent_5_mean is not None]
            )
            recent_5_median = median(recent_5_values)

            for runner in race_predictions:
                runner.value_score = round(
                    self._compute_value_score(
                        runner=runner,
                        field_size=field_size,
                        strength_cutoff_rank=strength_cutoff_rank,
                        strength_floor_score=strength_floor_score,
                    ),
                    3,
                )

            value_order = sorted(
                race_predictions,
                key=lambda runner: (-runner.value_score, runner.horse_no),
            )
            for rank, runner in enumerate(value_order, start=1):
                runner.value_rank = rank

            self._assign_marks(
                race_predictions=race_predictions,
                recent_5_median=recent_5_median,
                strength_cutoff_rank=max(field_size // 2, 1),
            )
            predictions[race_id] = sorted(race_predictions, key=lambda runner: runner.horse_no)

        return predictions

    def _build_prediction(self, row: RunnerInput) -> RunnerPrediction:
        strength_score = round(self._compute_strength_score(row), 3)
        return RunnerPrediction(
            race_id=row.race_id,
            race_date=row.race_date,
            course_name=row.course_name,
            race_no=row.race_no,
            race_name=row.race_name,
            horse_id=row.horse_id,
            horse_name=row.horse_name,
            horse_no=row.horse_no,
            recent_n_runs=row.recent_n_runs,
            recent_3_mean=row.recent_3_mean,
            recent_5_mean=row.recent_5_mean,
            last_time_index_score=row.last_time_index_score,
            time_index_trend=row.time_index_trend,
            days_since_last_race=row.days_since_last_race,
            feature_confidence=row.feature_confidence,
            popularity=row.popularity,
            win_odds=row.win_odds,
            finish_position=row.finish_position,
            popularity_rank=None,
            strength_score=strength_score,
            strength_rank=0,
            value_score=0.0,
            value_rank=0,
            mark=None,
            danger_flag=False,
        )

    def _compute_strength_score(self, row: RunnerInput) -> float:
        recent_5 = row.recent_5_mean if row.recent_5_mean is not None else 35.0
        recent_3 = row.recent_3_mean if row.recent_3_mean is not None else recent_5
        last_score = row.last_time_index_score if row.last_time_index_score is not None else recent_5
        trend = clamp(row.time_index_trend or 0.0, -15.0, 15.0)

        base_strength = (
            recent_5 * 0.60
            + recent_3 * 0.25
            + last_score * 0.15
            + trend * 0.10
        )

        confidence_multiplier = 0.75 + (row.feature_confidence * 0.25)
        run_multiplier = run_count_multiplier(row.recent_n_runs)
        freshness_multiplier = freshness_multiplier_for_days(row.days_since_last_race)
        return base_strength * confidence_multiplier * run_multiplier * freshness_multiplier

    def _compute_value_score(
        self,
        runner: RunnerPrediction,
        field_size: int,
        strength_cutoff_rank: int,
        strength_floor_score: float,
    ) -> float:
        popularity_rank = runner.popularity_rank or field_size
        odds = runner.win_odds if runner.win_odds is not None else 999.0

        eligible_strength = (
            runner.strength_rank <= 5
            or (
                runner.strength_rank <= strength_cutoff_rank
                and runner.strength_score >= strength_floor_score
            )
        )
        if not eligible_strength:
            return -10.0 - runner.strength_rank

        if odds < 5.0 or odds > 50.0:
            return -5.0 - max(0, runner.strength_rank - 1)

        rank_gap = popularity_rank - runner.strength_rank
        value_score = rank_gap * 1.25

        if odds <= 7.0:
            value_score -= 1.5
        elif odds <= 10.0:
            value_score -= 0.5
        elif odds <= 25.0:
            value_score += 0.5

        if runner.strength_rank == 1:
            value_score += 0.5
        elif runner.strength_rank >= 5:
            value_score -= 0.5

        if runner.feature_confidence < 0.6:
            value_score -= 1.0
        if runner.days_since_last_race is not None and runner.days_since_last_race > 365:
            value_score -= 1.0

        return value_score

    def _assign_marks(
        self,
        race_predictions: list[RunnerPrediction],
        recent_5_median: float | None,
        strength_cutoff_rank: int,
    ) -> None:
        for runner in race_predictions:
            recent_5_is_weak = (
                recent_5_median is not None
                and runner.recent_5_mean is not None
                and runner.recent_5_mean <= recent_5_median
            )
            popularity_rank = runner.popularity_rank or 99
            rank_gap = popularity_rank - runner.strength_rank
            odds = runner.win_odds if runner.win_odds is not None else 999.0
            if (
                popularity_rank <= 3
                and runner.strength_rank >= 8
                and rank_gap <= -5
                and runner.feature_confidence >= 0.6
                and runner.feature_confidence >= 0.8
                and recent_5_is_weak
                and odds <= 8.0
            ):
                runner.danger_flag = True

        available = sorted(race_predictions, key=lambda runner: (runner.strength_rank, runner.horse_no))
        if available and available[0].feature_confidence >= 0.6:
            available[0].mark = "◎"

        if len(available) >= 2 and available[1].mark is None:
            available[1].mark = "○"

        value_candidates = [
            runner
            for runner in sorted(race_predictions, key=lambda runner: (runner.value_rank, runner.horse_no))
            if runner.mark is None and runner.value_rank == 1 and runner.strength_rank <= 5
        ]
        if value_candidates:
            value_candidates[0].mark = "▲"

        star_candidates = [
            runner
            for runner in sorted(race_predictions, key=lambda runner: (runner.value_rank, runner.horse_no))
            if runner.mark is None
            and (runner.popularity_rank or 99) >= 6
            and runner.value_rank <= 3
            and runner.strength_rank <= 6
            and runner.feature_confidence >= 0.6
        ]
        if star_candidates:
            star_candidates[0].mark = "☆"

        delta_candidates: list[RunnerPrediction] = []
        for runner in sorted(race_predictions, key=lambda runner: (runner.strength_rank, runner.value_rank, runner.horse_no)):
            if runner.mark is None and (runner.strength_rank <= 5 or runner.value_rank <= 3):
                delta_candidates.append(runner)
        for runner in delta_candidates[:2]:
            runner.mark = "△"

    def _build_finish_summary(self, runners: list[RunnerPrediction]) -> dict[str, Any]:
        return {
            "selections": len(runners),
            "win_rate": ratio(sum(1 for runner in runners if runner.finish_position == 1), len(runners)),
            "place_rate": ratio(
                sum(1 for runner in runners if runner.finish_position is not None and runner.finish_position <= 3),
                len(runners),
            ),
        }

    def _build_roi_summary(
        self,
        runners: list[RunnerPrediction],
        payout_map: dict[tuple[str, str, str], int],
    ) -> dict[str, Any]:
        win_return = 0
        place_return = 0
        for runner in runners:
            horse_key = f"{runner.horse_no:02d}"
            win_return += payout_map.get((runner.race_id, "WIN", horse_key), 0)
            place_return += payout_map.get((runner.race_id, "PLACE", horse_key), 0)

        return {
            "selections": len(runners),
            "win_rate": ratio(sum(1 for runner in runners if runner.finish_position == 1), len(runners)),
            "place_rate": ratio(
                sum(1 for runner in runners if runner.finish_position is not None and runner.finish_position <= 3),
                len(runners),
            ),
            "win_roi": roi(win_return, len(runners)),
            "place_roi": roi(place_return, len(runners)),
        }

    def _build_danger_summary(self, runners: list[RunnerPrediction]) -> dict[str, Any]:
        poor_finish_count = sum(
            1 for runner in runners if runner.finish_position is not None and runner.finish_position >= 4
        )
        popularity_distribution = build_distribution(
            [runner.popularity_rank for runner in runners if runner.popularity_rank is not None]
        )
        strength_distribution = build_distribution([runner.strength_rank for runner in runners])
        return {
            "selections": len(runners),
            "poor_finish_rate": ratio(poor_finish_count, len(runners)),
            "win_rate": ratio(sum(1 for runner in runners if runner.finish_position == 1), len(runners)),
            "place_rate": ratio(
                sum(1 for runner in runners if runner.finish_position is not None and runner.finish_position <= 3),
                len(runners),
            ),
            "popularity_rank_distribution": popularity_distribution,
            "strength_rank_distribution": strength_distribution,
        }

    def _build_saved_summary(self, prediction_run_id: str, target_race_ids: list[str]) -> dict[str, Any]:
        sample_race_ids = target_race_ids[:5]
        placeholders = ",".join(["?"] * len(sample_race_ids)) if sample_race_ids else "''"
        with sqlite_connection(self._db_path) as connection:
            agent_scores_count = connection.execute(
                "SELECT COUNT(*) FROM agent_scores WHERE prediction_run_id = ? AND agent_id = ?",
                [prediction_run_id, AGENT_ID],
            ).fetchone()[0]
            agent_predictions_count = connection.execute(
                "SELECT COUNT(*) FROM agent_predictions WHERE prediction_run_id = ? AND agent_id = ?",
                [prediction_run_id, AGENT_ID],
            ).fetchone()[0]
            mark_counts = [
                dict(row)
                for row in connection.execute(
                    """
                    SELECT COALESCE(mark, '(none)') AS mark, COUNT(*) AS count
                    FROM agent_predictions
                    WHERE prediction_run_id = ? AND agent_id = ?
                    GROUP BY COALESCE(mark, '(none)')
                    ORDER BY mark
                    """,
                    [prediction_run_id, AGENT_ID],
                ).fetchall()
            ]
            sample_rows = []
            if sample_race_ids:
                sample_rows = [
                    dict(row)
                    for row in connection.execute(
                        f"""
                        SELECT
                          ap.race_id,
                          r.date,
                          r.course_name,
                          r.race_no,
                          e.horse_no,
                          h.horse_name,
                          ap.mark,
                          ap.predicted_rank,
                          ap.recommended_flag,
                          ap.hidden_pick_flag,
                          ascore.raw_score,
                          ascore.normalized_score,
                          ascore.confidence
                        FROM agent_predictions ap
                        INNER JOIN agent_scores ascore
                          ON ascore.prediction_run_id = ap.prediction_run_id
                         AND ascore.race_id = ap.race_id
                         AND ascore.horse_id = ap.horse_id
                         AND ascore.agent_id = ap.agent_id
                        INNER JOIN races r
                          ON r.race_id = ap.race_id
                        INNER JOIN entries e
                          ON e.race_id = ap.race_id
                         AND e.horse_id = ap.horse_id
                        LEFT JOIN horses h
                          ON h.horse_id = ap.horse_id
                        WHERE ap.prediction_run_id = ?
                          AND ap.agent_id = ?
                          AND ap.race_id IN ({placeholders})
                          AND ap.mark IS NOT NULL
                        ORDER BY r.date, ap.race_id, ap.predicted_rank, e.horse_no
                        LIMIT 40
                        """,
                        [prediction_run_id, AGENT_ID, *sample_race_ids],
                    ).fetchall()
                ]
        return {
            "agent_scores_count": int(agent_scores_count),
            "agent_predictions_count": int(agent_predictions_count),
            "mark_counts": mark_counts,
            "sample_rows": sample_rows,
        }


def run_count_multiplier(recent_n_runs: int) -> float:
    if recent_n_runs >= 5:
        return 1.0
    if recent_n_runs == 4:
        return 0.95
    if recent_n_runs == 3:
        return 0.90
    if recent_n_runs == 2:
        return 0.80
    if recent_n_runs == 1:
        return 0.65
    return 0.50


def freshness_multiplier_for_days(days_since_last_race: int | None) -> float:
    if days_since_last_race is None:
        return 0.90
    if days_since_last_race > 365:
        return 0.80
    if days_since_last_race > 180:
        return 0.92
    return 1.0


def clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def ratio(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round(numerator / denominator, 4)


def roi(total_return: int, selections: int) -> float:
    if selections == 0:
        return 0.0
    return round(total_return / (selections * 100), 4)


def to_float(value: Any) -> float | None:
    return None if value is None else float(value)


def to_int(value: Any) -> int | None:
    return None if value is None else int(value)


def median(values: list[float]) -> float | None:
    if not values:
        return None
    mid = len(values) // 2
    if len(values) % 2 == 1:
        return values[mid]
    return (values[mid - 1] + values[mid]) / 2


def ceil_div(left: int, right: int) -> int:
    return (left + right - 1) // right


def build_distribution(values: list[int]) -> list[dict[str, int]]:
    counts: dict[int, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return [{"value": key, "count": counts[key]} for key in sorted(counts)]


def build_normalized_score_map(runners: list[RunnerPrediction]) -> dict[str, float]:
    scores = [runner.strength_score for runner in runners]
    min_score = min(scores)
    max_score = max(scores)
    if max_score == min_score:
        return {runner.horse_id: 50.0 for runner in runners}
    return {
        runner.horse_id: round(((runner.strength_score - min_score) / (max_score - min_score)) * 100.0, 3)
        for runner in runners
    }


def build_prediction_confidence(runner: RunnerPrediction) -> float:
    confidence = runner.feature_confidence
    if runner.recent_n_runs < 3:
        confidence -= 0.2
    if runner.days_since_last_race is not None and runner.days_since_last_race > 365:
        confidence -= 0.1
    return clamp(confidence, 0.0, 1.0)


def build_prediction_texts(runner: RunnerPrediction) -> tuple[str, str, str]:
    positives: list[str] = []
    negatives: list[str] = []

    if runner.strength_rank <= 2:
        positives.append(f"strength_rank={runner.strength_rank}")
    if runner.mark in {"▲", "☆"}:
        positives.append(f"value_rank={runner.value_rank}")
    if runner.recent_5_mean is not None:
        positives.append(f"recent_5_mean={runner.recent_5_mean:.1f}")
    if runner.last_time_index_score is not None:
        positives.append(f"last_score={runner.last_time_index_score:.1f}")

    if runner.win_odds is not None and runner.win_odds < 5.0:
        negatives.append(f"low_odds={runner.win_odds:.1f}")
    if runner.days_since_last_race is not None and runner.days_since_last_race > 365:
        negatives.append(f"layoff_days={runner.days_since_last_race}")
    if runner.recent_n_runs < 3:
        negatives.append(f"recent_n_runs={runner.recent_n_runs}")

    summary = (
        f"strength={runner.strength_score:.3f}, rank={runner.strength_rank}, "
        f"value={runner.value_score:.3f}, value_rank={runner.value_rank}"
    )
    return summary, "; ".join(positives), "; ".join(negatives)


def build_metadata_json(runner: RunnerPrediction, normalized_score: float) -> str:
    return json.dumps(
        {
            "strength_score": runner.strength_score,
            "strength_rank": runner.strength_rank,
            "normalized_score": normalized_score,
            "value_score": runner.value_score,
            "value_rank": runner.value_rank,
            "popularity_rank": runner.popularity_rank,
            "win_odds": runner.win_odds,
            "feature_confidence": runner.feature_confidence,
            "recent_n_runs": runner.recent_n_runs,
            "days_since_last_race": runner.days_since_last_race,
            "danger_flag": runner.danger_flag,
        },
        ensure_ascii=False,
        sort_keys=True,
    )


def build_prediction_run_id(start_date: str, end_date: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"prediction_v0_1_0_{start_date.replace('-', '')}_{end_date.replace('-', '')}_{stamp}"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()
