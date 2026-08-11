from __future__ import annotations

import hashlib
import math
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

from src.common.sqlite_connection import sqlite_connection
from src.features.time_index.schema import (
    RESULT_TIME_INDEX_SCORES_DDL,
    TIME_INDEX_BASELINES_DDL,
    TIME_INDEX_INDEXES_DDL,
)


FEATURE_VERSION = "feature_v0.1.0"
MIN_BASELINE_SAMPLE_COUNT = 3
SECONDS_TO_POINT = 5.0
BASE_TIME_SCORE_MIN = 30.0
BASE_TIME_SCORE_MAX = 100.0
TIME_INDEX_SCORE_MIN = 0.0
TIME_INDEX_SCORE_MAX = 110.0
MATCH_LEVELS = (
    "exact_class",
    "no_class",
    "course_surface_distance",
)
MATCH_LEVEL_CONFIDENCE_CAPS = {
    "exact_class": 1.0,
    "no_class": 0.8,
    "course_surface_distance": 0.6,
}


@dataclass(frozen=True)
class BaselineRecord:
    baseline_id: str
    condition_key: str
    match_level: str
    course_name: str
    surface: str
    distance: int
    track_condition: str | None
    race_class: str | None
    baseline_seconds: float
    sample_count: int
    from_date: str
    to_date: str
    confidence: float
    feature_version: str
    computed_at: str


@dataclass(frozen=True)
class TimeIndexScoreRecord:
    race_id: str
    horse_id: str
    baseline_id: str | None
    finish_seconds: float | None
    baseline_seconds: float | None
    base_time_score: float | None
    margin_score: float
    final_3f_score: float
    race_level_score: float
    time_index_score: float | None
    time_index_confidence: float
    feature_version: str
    computed_at: str


class TimeIndexGenerator:
    def __init__(self, db_path: str | Path) -> None:
        self._db_path = db_path

    def ensure_schema(self) -> None:
        with sqlite_connection(self._db_path) as connection:
            connection.execute(TIME_INDEX_BASELINES_DDL)
            connection.execute(RESULT_TIME_INDEX_SCORES_DDL)
            self._ensure_time_index_baseline_columns(connection)
            for ddl in TIME_INDEX_INDEXES_DDL:
                connection.execute(ddl)
            connection.commit()

    def generate(self, start_date: str, end_date: str, feature_version: str = FEATURE_VERSION) -> tuple[int, int]:
        self.ensure_schema()
        computed_at = datetime.now(timezone.utc).isoformat()

        with sqlite_connection(self._db_path) as connection:
            race_rows = connection.execute(
                """
                SELECT
                  r.race_id,
                  r.date,
                  r.course_name,
                  r.surface,
                  r.distance,
                  r.track_condition,
                  r.class_name,
                  rs.horse_id,
                  rs.finish_position,
                  rs.finish_time,
                  rs.margin,
                  rs.last3f
                FROM races r
                INNER JOIN results rs
                  ON rs.race_id = r.race_id
                WHERE r.date BETWEEN ? AND ?
                ORDER BY r.date, r.race_id, rs.finish_position, rs.horse_id
                """,
                [start_date, end_date],
            ).fetchall()

            baselines = self._build_baselines(race_rows, start_date, end_date, feature_version, computed_at)
            race_last3f_scores = self._build_final_3f_scores(race_rows)
            score_records = self._build_time_index_scores(
                race_rows,
                baselines,
                race_last3f_scores,
                feature_version,
                computed_at,
            )

            connection.execute(
                "DELETE FROM time_index_baselines WHERE from_date = ? AND to_date = ? AND feature_version = ?",
                [start_date, end_date, feature_version],
            )
            connection.execute(
                """
                DELETE FROM result_time_index_scores
                WHERE feature_version = ?
                  AND race_id IN (
                    SELECT race_id FROM races WHERE date BETWEEN ? AND ?
                  )
                """,
                [feature_version, start_date, end_date],
            )

            connection.executemany(
                """
                INSERT INTO time_index_baselines (
                  baseline_id, condition_key, match_level, course_name, surface, distance, track_condition, race_class,
                  baseline_seconds, sample_count, from_date, to_date, confidence, feature_version, computed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        item.baseline_id,
                        item.condition_key,
                        item.match_level,
                        item.course_name,
                        item.surface,
                        item.distance,
                        item.track_condition,
                        item.race_class,
                        item.baseline_seconds,
                        item.sample_count,
                        item.from_date,
                        item.to_date,
                        item.confidence,
                        item.feature_version,
                        item.computed_at,
                    )
                    for item in baselines.values()
                ],
            )

            connection.executemany(
                """
                INSERT INTO result_time_index_scores (
                  race_id, horse_id, baseline_id, finish_seconds, baseline_seconds, base_time_score,
                  margin_score, final_3f_score, race_level_score, time_index_score, time_index_confidence,
                  feature_version, computed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        item.race_id,
                        item.horse_id,
                        item.baseline_id,
                        item.finish_seconds,
                        item.baseline_seconds,
                        item.base_time_score,
                        item.margin_score,
                        item.final_3f_score,
                        item.race_level_score,
                        item.time_index_score,
                        item.time_index_confidence,
                        item.feature_version,
                        item.computed_at,
                    )
                    for item in score_records
                ],
            )
            connection.commit()

        return len(baselines), len(score_records)

    @staticmethod
    def _ensure_time_index_baseline_columns(connection: sqlite3.Connection) -> None:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(time_index_baselines)").fetchall()}
        if "condition_key" not in columns:
            connection.execute("ALTER TABLE time_index_baselines ADD COLUMN condition_key TEXT")
        if "match_level" not in columns:
            connection.execute("ALTER TABLE time_index_baselines ADD COLUMN match_level TEXT")

    def _build_baselines(
        self,
        race_rows: list[sqlite3.Row],
        start_date: str,
        end_date: str,
        feature_version: str,
        computed_at: str,
    ) -> dict[tuple[str, str], BaselineRecord]:
        winners: dict[tuple[str, str], list[float]] = {}

        for row in race_rows:
            if row["finish_position"] != 1:
                continue
            finish_seconds = parse_finish_time(row["finish_time"])
            if finish_seconds is None:
                continue
            for match_level, condition_key, key in build_condition_variants(row):
                winners.setdefault((match_level, condition_key), []).append(finish_seconds)

        baselines: dict[tuple[str, str], BaselineRecord] = {}
        for (match_level, condition_key), seconds_list in winners.items():
            key = parse_condition_key(condition_key, match_level)
            sample_count = len(seconds_list)
            baseline_seconds = round(float(median(seconds_list)), 3)
            baseline_id = make_baseline_id(match_level, condition_key, start_date, end_date, feature_version)
            baselines[(match_level, condition_key)] = BaselineRecord(
                baseline_id=baseline_id,
                condition_key=condition_key,
                match_level=match_level,
                course_name=key[0],
                surface=key[1],
                distance=key[2],
                track_condition=key[3],
                race_class=key[4],
                baseline_seconds=baseline_seconds,
                sample_count=sample_count,
                from_date=start_date,
                to_date=end_date,
                confidence=baseline_confidence(sample_count),
                feature_version=feature_version,
                computed_at=computed_at,
            )
        return baselines

    def _build_final_3f_scores(self, race_rows: list[sqlite3.Row]) -> dict[tuple[str, str], float]:
        by_race: dict[str, list[tuple[str, float]]] = {}
        for row in race_rows:
            last3f = row["last3f"]
            if last3f is None:
                continue
            by_race.setdefault(row["race_id"], []).append((row["horse_id"], float(last3f)))

        scores: dict[tuple[str, str], float] = {}
        for race_id, items in by_race.items():
            items.sort(key=lambda item: (item[1], item[0]))
            total = len(items)
            bottom_threshold = math.ceil(total * 0.25)
            for index, (horse_id, _) in enumerate(items, start=1):
                if index == 1:
                    score = 5.0
                elif index == 2:
                    score = 3.0
                elif index == 3:
                    score = 2.0
                elif total >= 4 and index > total - bottom_threshold:
                    score = -2.0
                else:
                    score = 0.0
                scores[(race_id, horse_id)] = score
        return scores

    def _build_time_index_scores(
        self,
        race_rows: list[sqlite3.Row],
        baselines: dict[tuple[str, str], BaselineRecord],
        race_last3f_scores: dict[tuple[str, str], float],
        feature_version: str,
        computed_at: str,
    ) -> list[TimeIndexScoreRecord]:
        records: list[TimeIndexScoreRecord] = []

        for row in race_rows:
            baseline = select_baseline(row, baselines)
            finish_seconds = parse_finish_time(row["finish_time"])
            base_time_score: float | None = None
            total_score: float | None = None
            margin_score = compute_margin_score(row["finish_position"], row["margin"])
            final_3f_score = race_last3f_scores.get((row["race_id"], row["horse_id"]), 0.0)
            race_level_score = 0.0
            confidence = baseline.confidence if baseline is not None else 0.0

            if baseline is not None and finish_seconds is not None:
                base_time_score = round(
                    clamp(
                        70.0 + ((baseline.baseline_seconds - finish_seconds) * SECONDS_TO_POINT),
                        BASE_TIME_SCORE_MIN,
                        BASE_TIME_SCORE_MAX,
                    ),
                    3,
                )
                total_score = round(
                    clamp(
                        base_time_score + margin_score + final_3f_score + race_level_score,
                        TIME_INDEX_SCORE_MIN,
                        TIME_INDEX_SCORE_MAX,
                    ),
                    3,
                )
            else:
                confidence -= 0.2

            if row["last3f"] is None:
                confidence -= 0.1

            if baseline is not None:
                confidence = min(confidence, MATCH_LEVEL_CONFIDENCE_CAPS.get(baseline.match_level, 0.0))

            records.append(
                TimeIndexScoreRecord(
                    race_id=row["race_id"],
                    horse_id=row["horse_id"],
                    baseline_id=None if baseline is None else baseline.baseline_id,
                    finish_seconds=finish_seconds,
                    baseline_seconds=None if baseline is None else baseline.baseline_seconds,
                    base_time_score=base_time_score,
                    margin_score=margin_score,
                    final_3f_score=final_3f_score,
                    race_level_score=race_level_score,
                    time_index_score=total_score,
                    time_index_confidence=round(clamp(confidence, 0.0, 1.0), 3),
                    feature_version=feature_version,
                    computed_at=computed_at,
                )
            )
        return records


def make_condition_key(row: sqlite3.Row) -> tuple[str, str, int, str | None, str | None]:
    return (
        row["course_name"],
        row["surface"],
        int(row["distance"]),
        row["track_condition"],
        row["class_name"],
    )


def make_baseline_id(
    match_level: str,
    condition_key: str,
    start_date: str,
    end_date: str,
    feature_version: str,
) -> str:
    material = "|".join(
        [
            feature_version,
            start_date,
            end_date,
            match_level,
            condition_key,
        ]
    )
    return hashlib.sha1(material.encode("utf-8")).hexdigest()[:24]


def build_condition_variants(row: sqlite3.Row) -> list[tuple[str, str, tuple[str, str, int, str | None, str | None]]]:
    exact_key = make_condition_key(row)
    no_class_key = (
        row["course_name"],
        row["surface"],
        int(row["distance"]),
        row["track_condition"],
        None,
    )
    course_surface_distance_key = (
        row["course_name"],
        row["surface"],
        int(row["distance"]),
        None,
        None,
    )
    return [
        ("exact_class", serialize_condition_key(exact_key), exact_key),
        ("no_class", serialize_condition_key(no_class_key), no_class_key),
        ("course_surface_distance", serialize_condition_key(course_surface_distance_key), course_surface_distance_key),
    ]


def select_baseline(
    row: sqlite3.Row,
    baselines: dict[tuple[str, str], BaselineRecord],
) -> BaselineRecord | None:
    for match_level, condition_key, _ in build_condition_variants(row):
        baseline = baselines.get((match_level, condition_key))
        if baseline is not None and baseline.sample_count >= MIN_BASELINE_SAMPLE_COUNT:
            return baseline
    return None


def serialize_condition_key(key: tuple[str, str, int, str | None, str | None]) -> str:
    return "|".join(
        [
            key[0],
            key[1],
            str(key[2]),
            key[3] or "",
            key[4] or "",
        ]
    )


def parse_condition_key(
    condition_key: str,
    match_level: str,
) -> tuple[str, str, int, str | None, str | None]:
    course_name, surface, distance_text, track_condition, race_class = condition_key.split("|", 4)
    track_condition_value = track_condition or None
    race_class_value = race_class or None
    if match_level == "course_surface_distance":
        track_condition_value = None
        race_class_value = None
    elif match_level == "no_class":
        race_class_value = None
    return (
        course_name,
        surface,
        int(distance_text),
        track_condition_value,
        race_class_value,
    )


def parse_finish_time(value: str | None) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if ":" in text:
        minute_text, second_text = text.split(":", 1)
        return round((int(minute_text) * 60.0) + float(second_text), 3)

    digits = "".join(ch for ch in text if ch.isdigit())
    if not digits:
        return None
    if set(digits) == {"0"}:
        return None
    if len(digits) <= 2:
        return float(digits)
    if len(digits) == 3:
        return round(int(digits[:2]) + (int(digits[2]) / 10.0), 3)

    minute_text = digits[:-3]
    seconds_text = digits[-3:-1]
    tenth_text = digits[-1]
    return round((int(minute_text) * 60.0) + int(seconds_text) + (int(tenth_text) / 10.0), 3)


def baseline_confidence(sample_count: int) -> float:
    if sample_count >= 30:
        return 1.0
    if sample_count >= 15:
        return 0.8
    if sample_count >= 8:
        return 0.6
    if sample_count >= 3:
        return 0.4
    return 0.2


def compute_margin_score(finish_position: int | None, margin: float | None) -> float:
    if finish_position == 1:
        return 3.0
    if finish_position == 2 and margin is not None and margin <= 0.2:
        return 2.0
    if finish_position == 3 and margin is not None and margin <= 0.3:
        return 1.0
    if margin is not None and margin >= 2.0:
        return -6.0
    if margin is not None and margin >= 1.0:
        return -3.0
    return 0.0


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(value, maximum))
