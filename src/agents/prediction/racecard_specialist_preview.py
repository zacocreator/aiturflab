from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.agents.prediction.condition_agent_v0 import (
    ConditionAgentV0,
    ConditionRunnerInput,
    build_condition_mark,
)
from src.agents.prediction.pace_agent_v0 import PaceAgentV0, PaceRunnerInput, build_pace_mark
from src.agents.prediction.pedigree_agent_v0 import (
    PedigreeAgentV0,
    PedigreeRunnerInput,
    build_pedigree_mark,
)
from src.agents.prediction.racecard_index_agent_v0 import RacecardIndexAgentV0Preview
from src.agents.prediction.workout_agent_v0 import WorkoutAgentV0, WorkoutRunnerInput, build_workout_mark
from src.common.sqlite_connection import sqlite_connection
from src.features.condition.generator import (
    build_runner_condition_feature_row,
    select_prior_runs as select_condition_prior_runs,
)
from src.features.condition.repository import PastRun as ConditionPastRun
from src.features.condition.repository import TargetRunner as ConditionTargetRunner
from src.features.pace.generator import (
    build_runner_context,
    build_runner_pace_feature_row,
    infer_expected_pace_type,
    select_prior_runs as select_pace_prior_runs,
)
from src.features.pace.repository import PacePastRun, TargetPaceRunner
from src.features.pedigree.generator import (
    build_runs_by_key,
    build_runner_pedigree_feature_row,
    select_prior_runs as select_pedigree_prior_runs,
)
from src.features.pedigree.repository import (
    PedigreePastRun,
    PedigreeRepository,
    TargetPedigreeRunner,
    normalize_name,
)
from src.features.workout.generator import build_runner_workout_feature_row
from src.features.workout.repository import TargetRunner as WorkoutTargetRunner
from src.features.workout.repository import WorkoutRepository, lookback_start


@dataclass(frozen=True)
class RacecardRunner:
    snapshot_id: str
    race_id: str
    race_date: str
    course_name: str
    race_no: int
    race_name: str | None
    surface: str
    distance: int
    track_condition: str | None
    class_name: str | None
    horse_id: str
    horse_name: str | None
    horse_no: int


class RacecardSpecialistPreview:
    """Preview specialist agents against racecard entries without post-race results."""

    def __init__(self, racecard_db_path: str | Path, feature_db_path: str | Path) -> None:
        self._racecard_db_path = racecard_db_path
        self._feature_db_path = feature_db_path

    def run_preview(
        self,
        race_id: str,
        index_feature_version: str = "feature_v0.1.0",
        workout_feature_version: str = "feature_v0.2.0",
        condition_feature_version: str = "feature_v0.3.0",
        pedigree_feature_version: str = "feature_v0.4.1",
        pace_feature_version: str = "feature_v0.5.2",
        snapshot_status: str = "active",
    ) -> dict[str, Any]:
        targets = self._load_racecard_targets(race_id, snapshot_status)
        if not targets:
            return {"race_id": race_id, "error": "racecard snapshot not found", "agents": {}}

        index_preview = RacecardIndexAgentV0Preview(
            self._racecard_db_path,
            self._feature_db_path,
        ).run_preview(race_id=race_id, feature_version=index_feature_version, snapshot_status=snapshot_status)
        market_data_available = bool(index_preview.get("market_data_available"))
        return {
            "race": self._build_race_summary(targets[0]),
            "snapshot_id": targets[0].snapshot_id,
            "target_runner_count": len(targets),
            "market_data_available": market_data_available,
            "market_data_note": (
                "latest WIN odds from odds_snapshots are used for popularity/value logic."
                if market_data_available
                else "racecard_entries does not include odds and no odds_snapshots are available. Value/odds logic is disabled."
            ),
            "agents": {
                "index_agent_v0": index_preview,
                "pace_agent_v0": self._preview_pace(targets, pace_feature_version),
                "condition_agent_v0": self._preview_condition(targets, condition_feature_version),
                "pedigree_agent_v0": self._preview_pedigree(targets, pedigree_feature_version),
                "workout_agent_v0": self._preview_workout(targets, workout_feature_version),
            },
        }

    def _preview_condition(self, targets: list[RacecardRunner], feature_version: str) -> dict[str, Any]:
        horse_ids = [target.horse_id for target in targets]
        past_runs = self._load_condition_past_runs(horse_ids, max(target.race_date for target in targets))
        timestamp = datetime.now(timezone.utc).isoformat()
        rows: list[ConditionRunnerInput] = []
        for target in targets:
            feature = build_runner_condition_feature_row(
                target=ConditionTargetRunner(
                    race_id=target.race_id,
                    horse_id=target.horse_id,
                    race_date=target.race_date,
                    course_name=target.course_name,
                    surface=target.surface,
                    distance=target.distance,
                    track_condition=target.track_condition or "",
                    class_name=target.class_name,
                    horse_no=target.horse_no,
                    horse_name=target.horse_name,
                ),
                prior_runs=select_condition_prior_runs(
                    past_runs.get(target.horse_id, []),
                    target.race_date,
                    target.race_id,
                ),
                feature_version=feature_version,
                feature_run_id=None,
                timestamp=timestamp,
            )
            rows.append(
                ConditionRunnerInput(
                    race_id=target.race_id,
                    race_date=target.race_date,
                    course_name=target.course_name,
                    race_no=target.race_no,
                    race_name=target.race_name,
                    horse_id=target.horse_id,
                    horse_name=target.horse_name,
                    horse_no=target.horse_no,
                    distance_fit_score=feature.distance_fit_score,
                    course_fit_score=feature.course_fit_score,
                    surface_fit_score=feature.surface_fit_score,
                    going_fit_score=feature.going_fit_score,
                    rotation_fit_score=feature.rotation_fit_score,
                    same_condition_runs=feature.same_condition_runs,
                    similar_condition_runs=feature.similar_condition_runs,
                    same_condition_place_rate=feature.same_condition_place_rate,
                    condition_feature_confidence=feature.condition_feature_confidence,
                    finish_position=None,
                )
            )
        race_scores = ConditionAgentV0(self._feature_db_path)._build_race_scores(rows)
        return self._agent_summary(
            "condition_agent_v0",
            feature_version,
            race_scores[targets[0].race_id],
            "condition_feature_confidence",
            build_condition_mark,
        )

    def _preview_pace(self, targets: list[RacecardRunner], feature_version: str) -> dict[str, Any]:
        horse_ids = [target.horse_id for target in targets]
        past_runs = self._load_pace_past_runs(horse_ids, max(target.race_date for target in targets))
        items = []
        for target in targets:
            prior = select_pace_prior_runs(past_runs.get(target.horse_id, []), target.race_date, target.race_id)
            pace_target = TargetPaceRunner(
                race_id=target.race_id,
                horse_id=target.horse_id,
                race_date=target.race_date,
                course_name=target.course_name,
                surface=target.surface,
                distance=target.distance,
                race_no=target.race_no,
                race_name=target.race_name,
                horse_no=target.horse_no,
                horse_name=target.horse_name,
            )
            items.append((pace_target, prior, build_runner_context(prior)))

        expected_pace_type, front_pressure = infer_expected_pace_type(items) if items else ("average", 0.0)
        timestamp = datetime.now(timezone.utc).isoformat()
        rows: list[PaceRunnerInput] = []
        for target, prior, context in items:
            feature = build_runner_pace_feature_row(
                target=target,
                prior_runs=prior,
                runner_context=context,
                expected_pace_type=expected_pace_type,
                front_pressure=front_pressure,
                feature_version=feature_version,
                feature_run_id=None,
                timestamp=timestamp,
            )
            rows.append(
                PaceRunnerInput(
                    race_id=target.race_id,
                    race_date=target.race_date,
                    course_name=target.course_name,
                    race_no=target.race_no,
                    race_name=target.race_name,
                    horse_id=target.horse_id,
                    horse_name=target.horse_name,
                    horse_no=target.horse_no,
                    recent_pace_delta=feature.recent_pace_delta,
                    recent_pace_delta_3r_mean=feature.recent_pace_delta_3r_mean,
                    recent_pace_delta_5r_mean=feature.recent_pace_delta_5r_mean,
                    pace_fit_fast_score=feature.pace_fit_fast_score,
                    pace_fit_slow_score=feature.pace_fit_slow_score,
                    preferred_pace_type=feature.preferred_pace_type,
                    expected_pace_type=feature.expected_pace_type,
                    pace_match_score=feature.pace_match_score,
                    running_style_proxy=feature.running_style_proxy,
                    front_pressure=feature.front_pressure,
                    style_advantage_score=feature.style_advantage_score,
                    valid_pace_run_count=feature.valid_pace_run_count,
                    valid_style_run_count=feature.valid_style_run_count,
                    pace_feature_confidence=feature.pace_feature_confidence,
                    finish_position=None,
                )
            )
        race_scores = PaceAgentV0(self._feature_db_path)._build_race_scores(rows)
        return self._agent_summary(
            "pace_agent_v0",
            feature_version,
            race_scores[targets[0].race_id],
            "pace_feature_confidence",
            build_pace_mark,
            extra_fields=["expected_pace_type", "preferred_pace_type", "running_style_proxy", "front_pressure"],
        )

    def _preview_pedigree(self, targets: list[RacecardRunner], feature_version: str) -> dict[str, Any]:
        pedigree_targets = self._load_pedigree_targets(targets)
        repository = PedigreeRepository(self._feature_db_path)
        past = repository.load_past_runs_for_pedigree_names(
            sire_names=[target.sire_name for target in pedigree_targets if target.sire_name],
            broodmare_sire_names=[target.broodmare_sire_name for target in pedigree_targets if target.broodmare_sire_name],
            end_date=max(target.race_date for target in pedigree_targets),
        )
        by_sire = build_runs_by_key(past, key_name="sire")
        by_bms = build_runs_by_key(past, key_name="bms")
        timestamp = datetime.now(timezone.utc).isoformat()
        rows: list[PedigreeRunnerInput] = []
        for target in pedigree_targets:
            feature = build_runner_pedigree_feature_row(
                target=target,
                sire_runs=select_pedigree_prior_runs(by_sire.get(target.sire_name or "", []), target.race_date, target.race_id),
                bms_runs=select_pedigree_prior_runs(
                    by_bms.get(target.broodmare_sire_name or "", []),
                    target.race_date,
                    target.race_id,
                ),
                feature_version=feature_version,
                feature_run_id=None,
                timestamp=timestamp,
            )
            rows.append(
                PedigreeRunnerInput(
                    race_id=target.race_id,
                    race_date=target.race_date,
                    course_name=target.course_name,
                    race_no=targets[0].race_no,
                    race_name=targets[0].race_name or "",
                    horse_id=target.horse_id,
                    horse_name=target.horse_name,
                    horse_no=target.horse_no,
                    sire_name=feature.sire_name,
                    broodmare_sire_name=feature.broodmare_sire_name,
                    sire_distance_fit_score=feature.sire_distance_fit_score,
                    sire_surface_fit_score=feature.sire_surface_fit_score,
                    sire_course_fit_score=feature.sire_course_fit_score,
                    bms_distance_fit_score=feature.bms_distance_fit_score,
                    bms_surface_fit_score=feature.bms_surface_fit_score,
                    pedigree_condition_score=feature.pedigree_condition_score,
                    sire_sample_count=feature.sire_sample_count,
                    bms_sample_count=feature.bms_sample_count,
                    similar_pedigree_runs=feature.similar_pedigree_runs,
                    pedigree_feature_confidence=feature.pedigree_feature_confidence,
                    finish_position=None,
                )
            )
        race_scores = PedigreeAgentV0(self._feature_db_path)._build_race_scores(rows)
        return self._agent_summary(
            "pedigree_agent_v0",
            feature_version,
            race_scores[targets[0].race_id],
            "pedigree_feature_confidence",
            build_pedigree_mark,
            extra_fields=["sire_name", "broodmare_sire_name", "similar_pedigree_runs"],
        )

    def _preview_workout(self, targets: list[RacecardRunner], feature_version: str) -> dict[str, Any]:
        horse_ids = [target.horse_id for target in targets]
        min_date = min(target.race_date for target in targets)
        max_date = max(target.race_date for target in targets)
        workouts = WorkoutRepository(self._feature_db_path).load_workouts_for_horses(
            horse_ids=horse_ids,
            start_date=lookback_start(min_date),
            end_date=max_date,
        )
        timestamp = datetime.now(timezone.utc).isoformat()
        rows: list[WorkoutRunnerInput] = []
        for target in targets:
            feature = build_runner_workout_feature_row(
                target=WorkoutTargetRunner(target.race_id, target.horse_id, target.race_date),
                workouts=workouts.get(target.horse_id, []),
                feature_version=feature_version,
                feature_run_id=None,
                timestamp=timestamp,
            )
            rows.append(
                WorkoutRunnerInput(
                    race_id=target.race_id,
                    race_date=target.race_date,
                    course_name=target.course_name,
                    race_no=target.race_no,
                    race_name=target.race_name or "",
                    horse_id=target.horse_id,
                    horse_name=target.horse_name,
                    horse_no=target.horse_no,
                    latest_workout_date=feature.latest_workout_date,
                    days_since_latest_workout=feature.days_since_latest_workout,
                    workout_count_7d=feature.workout_count_7d,
                    workout_count_14d=feature.workout_count_14d,
                    workout_count_30d=feature.workout_count_30d,
                    latest_course_type=feature.latest_course_type,
                    latest_distance=feature.latest_distance,
                    latest_time=feature.latest_time,
                    latest_last_3f=feature.latest_last_3f,
                    latest_last_1f=feature.latest_last_1f,
                    best_time_30d=feature.best_time_30d,
                    avg_time_30d=feature.avg_time_30d,
                    workout_intensity_score=feature.workout_intensity_score,
                    workout_freshness_score=feature.workout_freshness_score,
                    workout_feature_confidence=feature.workout_feature_confidence,
                    workout_comment=feature.workout_comment,
                    finish_position=None,
                )
            )
        race_scores = WorkoutAgentV0(self._feature_db_path)._build_race_scores(rows)
        return self._agent_summary(
            "workout_agent_v0",
            feature_version,
            race_scores[targets[0].race_id],
            "agent_confidence",
            build_workout_mark,
            extra_fields=["latest_workout_date", "latest_course_type", "workout_count_14d", "workout_comment"],
        )

    @staticmethod
    def _agent_summary(
        agent_id: str,
        feature_version: str,
        rows: list[Any],
        confidence_field: str,
        mark_builder: Any,
        extra_fields: list[str] | None = None,
    ) -> dict[str, Any]:
        ranked = [row for row in rows if row.rank is not None]
        unknown = [row for row in rows if row.rank is None]
        sorted_rows = sorted(rows, key=lambda row: (row.rank if row.rank is not None else 999, row.horse_no))
        runners = []
        for row in sorted_rows:
            payload = {
                "mark": mark_builder(row),
                "horse_no": row.horse_no,
                "horse_id": row.horse_id,
                "horse_name": row.horse_name,
                "rank": row.rank,
                "raw_score": row.raw_score,
                "normalized_score": row.normalized_score,
                "confidence": getattr(row, confidence_field),
            }
            for field in extra_fields or []:
                payload[field] = getattr(row, field)
            runners.append(payload)
        return {
            "agent_id": agent_id,
            "feature_version": feature_version,
            "output_runner_count": len(rows),
            "scored_runner_count": len(ranked),
            "unknown_count": len(unknown),
            "unknown_rate": round(len(unknown) / len(rows), 4) if rows else None,
            "marked": [row for row in runners if row["mark"] is not None],
            "all_runners": runners,
        }

    def _load_racecard_targets(self, race_id: str, snapshot_status: str) -> list[RacecardRunner]:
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
                  r.track_condition,
                  r.class_name,
                  e.horse_id,
                  e.horse_name,
                  e.horse_no
                FROM latest_snapshot ls
                INNER JOIN racecard_snapshots s ON s.snapshot_id = ls.snapshot_id
                INNER JOIN racecard_entries e ON e.snapshot_id = s.snapshot_id
                INNER JOIN races r ON r.race_id = e.race_id
                WHERE e.entry_status <> 'excluded'
                ORDER BY e.horse_no
                """,
                [race_id, snapshot_status],
            ).fetchall()
        return [
            RacecardRunner(
                snapshot_id=row["snapshot_id"],
                race_id=row["race_id"],
                race_date=row["race_date"],
                course_name=row["course_name"],
                race_no=int(row["race_no"]),
                race_name=row["race_name"],
                surface=row["surface"],
                distance=int(row["distance"]),
                track_condition=row["track_condition"],
                class_name=row["class_name"],
                horse_id=row["horse_id"],
                horse_name=row["horse_name"],
                horse_no=int(row["horse_no"]),
            )
            for row in rows
        ]

    def _load_condition_past_runs(self, horse_ids: list[str], end_date: str) -> dict[str, list[ConditionPastRun]]:
        placeholders = ",".join(["?"] * len(horse_ids))
        with sqlite_connection(self._feature_db_path) as connection:
            rows = connection.execute(
                f"""
                SELECT rs.race_id, rs.horse_id, r.date AS race_date, r.course_name, r.surface,
                       r.distance, r.track_condition, rs.finish_position
                FROM results rs
                INNER JOIN races r ON r.race_id = rs.race_id
                WHERE rs.horse_id IN ({placeholders})
                  AND r.date < ?
                ORDER BY rs.horse_id, r.date, rs.race_id
                """,
                [*horse_ids, end_date],
            ).fetchall()
        result: dict[str, list[ConditionPastRun]] = {}
        for row in rows:
            result.setdefault(row["horse_id"], []).append(
                ConditionPastRun(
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

    def _load_pace_past_runs(self, horse_ids: list[str], end_date: str) -> dict[str, list[PacePastRun]]:
        placeholders = ",".join(["?"] * len(horse_ids))
        with sqlite_connection(self._feature_db_path) as connection:
            rows = connection.execute(
                f"""
                SELECT rs.race_id, rs.horse_id, r.date AS race_date, r.course_name, r.surface,
                       r.distance, rs.finish_position, rs.corner_order, rpm.first3f, rpm.last3f
                FROM results rs
                INNER JOIN races r ON r.race_id = rs.race_id
                LEFT JOIN race_pace_metrics rpm ON rpm.race_id = rs.race_id
                WHERE rs.horse_id IN ({placeholders})
                  AND r.date < ?
                ORDER BY rs.horse_id, r.date, rs.race_id
                """,
                [*horse_ids, end_date],
            ).fetchall()
        result: dict[str, list[PacePastRun]] = {}
        for row in rows:
            result.setdefault(row["horse_id"], []).append(
                PacePastRun(
                    race_id=row["race_id"],
                    horse_id=row["horse_id"],
                    race_date=row["race_date"],
                    course_name=row["course_name"],
                    surface=row["surface"],
                    distance=int(row["distance"]),
                    finish_position=to_int(row["finish_position"]),
                    corner_order=row["corner_order"],
                    first3f=to_float(row["first3f"]),
                    last3f=to_float(row["last3f"]),
                )
            )
        return result

    def _load_pedigree_targets(self, targets: list[RacecardRunner]) -> list[TargetPedigreeRunner]:
        horse_ids = [target.horse_id for target in targets]
        placeholders = ",".join(["?"] * len(horse_ids))
        with sqlite_connection(self._feature_db_path) as connection:
            rows = connection.execute(
                f"""
                SELECT
                  h.horse_id,
                  (SELECT p.ancestor_registration_number FROM pedigree_ancestors p
                   WHERE p.horse_id = h.horse_id AND p.ancestor_index = 1) AS sire_id,
                  COALESCE(h.sire_name, (SELECT p.ancestor_name FROM pedigree_ancestors p
                   WHERE p.horse_id = h.horse_id AND p.ancestor_index = 1)) AS sire_name,
                  (SELECT p.ancestor_registration_number FROM pedigree_ancestors p
                   WHERE p.horse_id = h.horse_id AND p.ancestor_index = 3) AS broodmare_sire_id,
                  COALESCE(h.damsire_name, (SELECT p.ancestor_name FROM pedigree_ancestors p
                   WHERE p.horse_id = h.horse_id AND p.ancestor_index = 3)) AS broodmare_sire_name
                FROM horses h
                WHERE h.horse_id IN ({placeholders})
                """,
                horse_ids,
            ).fetchall()
        pedigree_map = {row["horse_id"]: dict(row) for row in rows}
        return [
            TargetPedigreeRunner(
                race_id=target.race_id,
                horse_id=target.horse_id,
                race_date=target.race_date,
                course_name=target.course_name,
                surface=target.surface,
                distance=target.distance,
                horse_no=target.horse_no,
                horse_name=target.horse_name,
                sire_id=pedigree_map.get(target.horse_id, {}).get("sire_id"),
                sire_name=normalize_name(pedigree_map.get(target.horse_id, {}).get("sire_name")),
                broodmare_sire_id=pedigree_map.get(target.horse_id, {}).get("broodmare_sire_id"),
                broodmare_sire_name=normalize_name(pedigree_map.get(target.horse_id, {}).get("broodmare_sire_name")),
            )
            for target in targets
        ]

    @staticmethod
    def _build_race_summary(target: RacecardRunner) -> dict[str, Any]:
        return {
            "race_id": target.race_id,
            "date": target.race_date,
            "course_name": target.course_name,
            "race_no": target.race_no,
            "race_name": target.race_name,
            "surface": target.surface,
            "distance": target.distance,
            "track_condition": target.track_condition,
        }


def to_int(value: object) -> int | None:
    return None if value is None else int(value)


def to_float(value: object) -> float | None:
    return None if value is None else float(value)
