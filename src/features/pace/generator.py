from __future__ import annotations

from bisect import bisect_left
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

from src.common.sqlite_connection import sqlite_connection
from src.features.pace.repository import PacePastRun, PaceRepository, TargetPaceRunner
from src.features.pace.schema import RUNNER_FEATURE_PACE_DDL, RUNNER_FEATURE_PACE_INDEXES_DDL


FEATURE_VERSION = "feature_v0.5.2"


@dataclass(frozen=True)
class RunnerPaceFeatureRow:
    race_id: str
    horse_id: str
    recent_pace_delta: float | None
    recent_pace_delta_3r_mean: float | None
    recent_pace_delta_5r_mean: float | None
    pace_fit_fast_score: float | None
    pace_fit_slow_score: float | None
    preferred_pace_type: str | None
    expected_pace_type: str
    pace_match_score: float | None
    running_style_proxy: str | None
    front_pressure: float
    style_advantage_score: float | None
    valid_pace_run_count: int
    valid_style_run_count: int
    pace_feature_confidence: float
    feature_version: str
    feature_run_id: str | None
    created_at: str
    updated_at: str


class RunnerFeaturePaceGenerator:
    def __init__(self, db_path: str | Path) -> None:
        self._db_path = db_path
        self._repository = PaceRepository(db_path)

    def ensure_schema(self) -> None:
        with sqlite_connection(self._db_path) as connection:
            connection.execute(RUNNER_FEATURE_PACE_DDL)
            for ddl in RUNNER_FEATURE_PACE_INDEXES_DDL:
                connection.execute(ddl)
            connection.commit()

    def generate_for_race_ids(
        self,
        race_ids: list[str],
        feature_version: str = FEATURE_VERSION,
        feature_run_id: str | None = None,
    ) -> int:
        self.ensure_schema()
        targets = self._repository.list_target_runners_by_race_ids(race_ids)
        if not targets:
            return 0

        max_race_date = max(target.race_date for target in targets)
        horse_ids = sorted({target.horse_id for target in targets if target.horse_id})
        past_runs_by_horse = self._repository.load_past_runs_for_horses(horse_ids=horse_ids, end_date=max_race_date)

        race_targets: dict[str, list[TargetPaceRunner]] = {}
        race_features: dict[str, list[tuple[TargetPaceRunner, list[PacePastRun], dict[str, object]]]] = {}
        for target in targets:
            prior_runs = select_prior_runs(past_runs_by_horse.get(target.horse_id, []), target.race_date, target.race_id)
            runner_context = build_runner_context(prior_runs)
            race_targets.setdefault(target.race_id, []).append(target)
            race_features.setdefault(target.race_id, []).append((target, prior_runs, runner_context))

        timestamp = datetime.now(timezone.utc).isoformat()
        rows: list[RunnerPaceFeatureRow] = []
        for race_id, items in race_features.items():
            expected_pace_type, front_pressure = infer_expected_pace_type(items)
            for target, prior_runs, runner_context in items:
                rows.append(
                    build_runner_pace_feature_row(
                        target=target,
                        prior_runs=prior_runs,
                        runner_context=runner_context,
                        expected_pace_type=expected_pace_type,
                        front_pressure=front_pressure,
                        feature_version=feature_version,
                        feature_run_id=feature_run_id,
                        timestamp=timestamp,
                    )
                )

        with sqlite_connection(self._db_path) as connection:
            placeholders = ",".join(["?"] * len(race_ids))
            connection.execute(
                f"""
                DELETE FROM runner_feature_pace
                WHERE feature_version = ?
                  AND race_id IN ({placeholders})
                """,
                [feature_version, *race_ids],
            )
            connection.executemany(
                """
                INSERT INTO runner_feature_pace (
                  race_id,
                  horse_id,
                  recent_pace_delta,
                  recent_pace_delta_3r_mean,
                  recent_pace_delta_5r_mean,
                  pace_fit_fast_score,
                  pace_fit_slow_score,
                  preferred_pace_type,
                  expected_pace_type,
                  pace_match_score,
                  running_style_proxy,
                  front_pressure,
                  style_advantage_score,
                  valid_pace_run_count,
                  valid_style_run_count,
                  pace_feature_confidence,
                  feature_version,
                  feature_run_id,
                  created_at,
                  updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        row.race_id,
                        row.horse_id,
                        row.recent_pace_delta,
                        row.recent_pace_delta_3r_mean,
                        row.recent_pace_delta_5r_mean,
                        row.pace_fit_fast_score,
                        row.pace_fit_slow_score,
                        row.preferred_pace_type,
                        row.expected_pace_type,
                        row.pace_match_score,
                        row.running_style_proxy,
                        row.front_pressure,
                        row.style_advantage_score,
                        row.valid_pace_run_count,
                        row.valid_style_run_count,
                        row.pace_feature_confidence,
                        row.feature_version,
                        row.feature_run_id,
                        row.created_at,
                        row.updated_at,
                    )
                    for row in rows
                ],
            )
            connection.commit()
        return len(rows)


def build_runner_pace_feature_row(
    target: TargetPaceRunner,
    prior_runs: list[PacePastRun],
    runner_context: dict[str, object],
    expected_pace_type: str,
    front_pressure: float,
    feature_version: str,
    feature_run_id: str | None,
    timestamp: str,
) -> RunnerPaceFeatureRow:
    recent_pace_delta = runner_context["recent_pace_delta"]
    recent_pace_delta_3r_mean = runner_context["recent_pace_delta_3r_mean"]
    recent_pace_delta_5r_mean = runner_context["recent_pace_delta_5r_mean"]
    pace_fit_fast_score = runner_context["pace_fit_fast_score"]
    pace_fit_slow_score = runner_context["pace_fit_slow_score"]
    preferred_pace_type = runner_context["preferred_pace_type"]
    running_style_proxy = runner_context["running_style_proxy"]
    valid_pace_run_count = runner_context["valid_pace_run_count"]
    valid_style_run_count = runner_context["valid_style_run_count"]
    confidence = compute_pace_feature_confidence(valid_pace_run_count, valid_style_run_count)

    if confidence <= 0.0:
        pace_match_score = None
        style_advantage_score = None
    else:
        pace_match_score = compute_pace_match_score(preferred_pace_type, expected_pace_type)
        style_advantage_score = compute_style_advantage_score(running_style_proxy, expected_pace_type, front_pressure)

    return RunnerPaceFeatureRow(
        race_id=target.race_id,
        horse_id=target.horse_id,
        recent_pace_delta=recent_pace_delta,
        recent_pace_delta_3r_mean=recent_pace_delta_3r_mean,
        recent_pace_delta_5r_mean=recent_pace_delta_5r_mean,
        pace_fit_fast_score=pace_fit_fast_score,
        pace_fit_slow_score=pace_fit_slow_score,
        preferred_pace_type=preferred_pace_type,
        expected_pace_type=expected_pace_type,
        pace_match_score=pace_match_score,
        running_style_proxy=running_style_proxy,
        front_pressure=front_pressure,
        style_advantage_score=style_advantage_score,
        valid_pace_run_count=valid_pace_run_count,
        valid_style_run_count=valid_style_run_count,
        pace_feature_confidence=confidence,
        feature_version=feature_version,
        feature_run_id=feature_run_id,
        created_at=timestamp,
        updated_at=timestamp,
    )


def select_prior_runs(horse_runs: list[PacePastRun], target_date: str, target_race_id: str) -> list[PacePastRun]:
    if not horse_runs:
        return []
    run_dates = [run.race_date for run in horse_runs]
    stop_index = bisect_left(run_dates, target_date)
    return [run for run in horse_runs[:stop_index] if run.race_id != target_race_id]


def build_runner_context(prior_runs: list[PacePastRun]) -> dict[str, object]:
    pace_runs = [run for run in prior_runs if pace_delta(run) is not None]
    style_runs = [(run, parse_running_style_proxy(run.corner_order)) for run in prior_runs]
    valid_style_labels = [style for _, style in style_runs if style != "unknown"]

    recent_pace_values = [pace_delta(run) for run in reversed(pace_runs)]
    recent_pace_values = [value for value in recent_pace_values if value is not None]
    recent_pace_delta = round(recent_pace_values[0], 3) if recent_pace_values else None
    recent_pace_delta_3r_mean = rounded_mean(recent_pace_values[:3])
    recent_pace_delta_5r_mean = rounded_mean(recent_pace_values[:5])

    fast_runs = [run for run in pace_runs if classify_pace_delta(pace_delta(run)) == "fast"]
    slow_runs = [run for run in pace_runs if classify_pace_delta(pace_delta(run)) == "slow"]
    avg_runs = [run for run in pace_runs if classify_pace_delta(pace_delta(run)) == "average"]

    pace_fit_fast_score = score_runs(fast_runs, threshold=4)
    pace_fit_slow_score = score_runs(slow_runs, threshold=4)
    pace_fit_average_score = score_runs(avg_runs, threshold=4)
    preferred_pace_type = infer_preferred_pace_type(
        pace_fit_fast_score=pace_fit_fast_score,
        pace_fit_slow_score=pace_fit_slow_score,
        pace_fit_average_score=pace_fit_average_score,
    )
    running_style_proxy = infer_running_style_proxy(valid_style_labels)

    return {
        "recent_pace_delta": recent_pace_delta,
        "recent_pace_delta_3r_mean": recent_pace_delta_3r_mean,
        "recent_pace_delta_5r_mean": recent_pace_delta_5r_mean,
        "pace_fit_fast_score": pace_fit_fast_score,
        "pace_fit_slow_score": pace_fit_slow_score,
        "preferred_pace_type": preferred_pace_type,
        "running_style_proxy": running_style_proxy,
        "valid_pace_run_count": len(pace_runs),
        "valid_style_run_count": len(valid_style_labels),
    }


def infer_expected_pace_type(items: list[tuple[TargetPaceRunner, list[PacePastRun], dict[str, object]]]) -> tuple[str, float]:
    target = items[0][0]
    front_count = 0
    stalker_count = 0
    for _, _, context in items:
        style = context["running_style_proxy"]
        if style == "front":
            front_count += 1
        elif style == "stalker":
            stalker_count += 1
    front_pressure = round(front_count + (stalker_count * 0.5), 3)
    profile = pace_threshold_profile(target.surface, target.distance)
    if front_count >= profile["fast_front_count"] or front_pressure >= profile["fast_front_pressure"]:
        return "fast", front_pressure
    if front_count <= profile["slow_front_count_max"] and front_pressure <= profile["slow_front_pressure_max"]:
        return "slow", front_pressure
    return "average", front_pressure


def pace_delta(run: PacePastRun) -> float | None:
    if run.first3f is None or run.last3f is None:
        return None
    return round(run.first3f - run.last3f, 3)


def classify_pace_delta(value: float | None) -> str | None:
    if value is None:
        return None
    if value >= 1.0:
        return "fast"
    if value <= -1.0:
        return "slow"
    return "average"


def parse_running_style_proxy(corner_order: str | None) -> str:
    if not corner_order:
        return "unknown"
    parts = [part for part in corner_order.split("-") if part and part != "00"]
    if not parts:
        return "unknown"
    try:
        last_pos = int(parts[-1])
    except ValueError:
        return "unknown"
    if last_pos <= 3:
        return "front"
    if last_pos <= 6:
        return "stalker"
    if last_pos <= 10:
        return "midpack"
    return "closer"


def infer_running_style_proxy(valid_style_labels: list[str]) -> str:
    if not valid_style_labels:
        return "unknown"
    counts = Counter(valid_style_labels[:5])
    return sorted(counts.items(), key=lambda item: (-item[1], style_order(item[0])))[0][0]


def style_order(style: str) -> int:
    order = {"front": 0, "stalker": 1, "midpack": 2, "closer": 3, "unknown": 4}
    return order.get(style, 99)


def outcome_score(finish_position: int | None) -> float:
    if finish_position is None or finish_position <= 0:
        return 50.0
    if finish_position == 1:
        return 100.0
    if finish_position <= 3:
        return 80.0
    if finish_position <= 5:
        return 60.0
    if finish_position <= 9:
        return 40.0
    return 20.0


def score_runs(runs: list[PacePastRun], threshold: int) -> float | None:
    if not runs:
        return None
    raw = mean(outcome_score(run.finish_position) for run in runs)
    shrink_factor = min(len(runs) / threshold, 1.0)
    adjusted = 50.0 + ((raw - 50.0) * shrink_factor)
    return round(adjusted, 3)


def infer_preferred_pace_type(
    pace_fit_fast_score: float | None,
    pace_fit_slow_score: float | None,
    pace_fit_average_score: float | None,
) -> str | None:
    candidates = {
        "fast": pace_fit_fast_score,
        "average": pace_fit_average_score,
        "slow": pace_fit_slow_score,
    }
    numeric = {key: value for key, value in candidates.items() if value is not None}
    if not numeric:
        return None
    return sorted(numeric.items(), key=lambda item: (-item[1], pace_type_order(item[0])))[0][0]


def pace_type_order(value: str) -> int:
    return {"fast": 0, "average": 1, "slow": 2}.get(value, 99)


def compute_pace_match_score(preferred_pace_type: str | None, expected_pace_type: str) -> float | None:
    if preferred_pace_type is None:
        return None
    if preferred_pace_type == expected_pace_type:
        return 80.0
    if "average" in {preferred_pace_type, expected_pace_type}:
        return 55.0
    return 30.0


def compute_style_advantage_score(running_style_proxy: str | None, expected_pace_type: str, front_pressure: float) -> float | None:
    if running_style_proxy is None or running_style_proxy == "unknown":
        return None
    if expected_pace_type == "fast":
        mapping = {"front": 35.0, "stalker": 55.0, "midpack": 75.0, "closer": 80.0}
        adjustment = min(front_pressure, 5.0) * 2.0
        return round(min(mapping[running_style_proxy] + adjustment, 90.0), 3)
    if expected_pace_type == "slow":
        mapping = {"front": 80.0, "stalker": 70.0, "midpack": 45.0, "closer": 30.0}
        adjustment = min(front_pressure, 5.0) * -2.0
        return round(max(mapping[running_style_proxy] + adjustment, 20.0), 3)
    mapping = {"front": 60.0, "stalker": 70.0, "midpack": 60.0, "closer": 50.0}
    return round(mapping[running_style_proxy], 3)


def compute_pace_feature_confidence(valid_pace_run_count: int, valid_style_run_count: int) -> float:
    if valid_pace_run_count <= 0 and valid_style_run_count <= 0:
        return 0.0
    if valid_pace_run_count >= 10 and valid_style_run_count >= 6:
        return 0.9
    if valid_pace_run_count >= 7 and valid_style_run_count >= 4:
        return 0.8
    if valid_pace_run_count >= 5:
        return 0.7
    if valid_pace_run_count >= 3:
        return 0.5
    if valid_pace_run_count >= 1 or valid_style_run_count >= 2:
        return 0.3
    return 0.0


def pace_threshold_profile(surface: str, distance: int) -> dict[str, float | int]:
    surface_group = normalize_surface_group(surface)
    band = distance_band(distance)

    # Keep the rule simple: only branch on surface x distance-band.
    if surface_group == "turf" and band == "short":
        return {
            "fast_front_count": 5,
            "fast_front_pressure": 8.0,
            "slow_front_count_max": 1,
            "slow_front_pressure_max": 2.0,
        }
    if surface_group == "turf":
        return {
            "fast_front_count": 5,
            "fast_front_pressure": 7.5,
            "slow_front_count_max": 1,
            "slow_front_pressure_max": 3.0,
        }
    if surface_group == "dirt" and band == "short":
        return {
            "fast_front_count": 5,
            "fast_front_pressure": 8.5,
            "slow_front_count_max": 1,
            "slow_front_pressure_max": 2.0,
        }
    if surface_group == "dirt":
        return {
            "fast_front_count": 5,
            "fast_front_pressure": 7.5,
            "slow_front_count_max": 1,
            "slow_front_pressure_max": 2.5,
        }
    return {
        "fast_front_count": 4,
        "fast_front_pressure": 6.5,
        "slow_front_count_max": 1,
        "slow_front_pressure_max": 2.5,
    }


def normalize_surface_group(surface: str | None) -> str:
    if surface in {"11", "12", "17", "18"}:
        return "turf"
    if surface in {"10", "23", "24"}:
        return "dirt"
    return "other"


def distance_band(distance: int | None) -> str:
    if distance is None:
        return "unknown"
    if distance <= 1400:
        return "short"
    if distance <= 2000:
        return "middle"
    return "long"


def rounded_mean(values: list[float]) -> float | None:
    numeric = [value for value in values if value is not None]
    if not numeric:
        return None
    return round(mean(numeric), 3)
