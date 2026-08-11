from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.features.workout.commentary import build_workout_supplement
from src.features.workout.repository import SavedWorkoutFeature


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Summarize runner_feature_workout coverage and availability.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path",
    )
    parser.add_argument("--race-id", action="append", default=[], help="Target race id. Repeatable.")
    parser.add_argument("--start-date", default=None, help="Target race start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", default=None, help="Target race end date (YYYY-MM-DD)")
    parser.add_argument("--feature-version", default="feature_v0.2.0")
    parser.add_argument("--summary-only", action="store_true", help="Emit summary without per-race coverage details")
    parser.add_argument("--skip-race-coverage", action="store_true", help="Skip race_coverage details")
    parser.add_argument("--limit-race-coverage", type=int, default=None, help="Limit race_coverage rows in output")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    conn = sqlite3.connect(args.db_path)
    conn.row_factory = sqlite3.Row
    try:
        summary = summarize_runner_feature_workout(
            conn=conn,
            db_path=args.db_path,
            race_ids=args.race_id,
            start_date=args.start_date,
            end_date=args.end_date,
            feature_version=args.feature_version,
            summary_only=args.summary_only,
            skip_race_coverage=args.skip_race_coverage,
            limit_race_coverage=args.limit_race_coverage,
        )
        if args.json:
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        else:
            print(render_summary(summary))
    finally:
        conn.close()


def summarize_runner_feature_workout(
    conn: sqlite3.Connection,
    db_path: str,
    race_ids: list[str],
    start_date: str | None,
    end_date: str | None,
    feature_version: str,
    summary_only: bool,
    skip_race_coverage: bool,
    limit_race_coverage: int | None,
) -> dict[str, Any]:
    exists = conn.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='runner_feature_workout'"
    ).fetchone()[0]
    if not exists:
        raise SystemExit("runner_feature_workout table not found.")

    where_sql, params = build_target_where_clause(race_ids, start_date, end_date)

    target_race_rows = conn.execute(
        f"""
        SELECT
          r.race_id,
          r.date,
          COUNT(e.horse_id) AS entry_count
        FROM races r
        INNER JOIN entries e
          ON e.race_id = r.race_id
        {where_sql}
        GROUP BY r.race_id, r.date
        ORDER BY r.date, r.race_id
        """,
        params,
    ).fetchall()

    if not target_race_rows:
        return {
            "db_path": db_path,
            "feature_version": feature_version,
            "race_count": 0,
            "entry_count": 0,
            "feature_count": 0,
            "workout_available_count": 0,
            "workout_coverage_rate": 0.0,
            "avg_workout_feature_confidence": None,
            "confidence_distribution": [],
            "course_type_counts": [],
            "latest_distance_counts": [],
            "race_coverage": [],
            "workout_comment_candidate_count": 0,
            "workout_supplement_candidate_count": 0,
            "race_coverage_returned_count": 0,
            "race_coverage_total_count": 0,
            "race_coverage_truncated": False,
            "filter": {
                "race_ids": race_ids,
                "start_date": start_date,
                "end_date": end_date,
            },
        }

    target_race_ids = [row["race_id"] for row in target_race_rows]
    feature_rows = load_feature_rows(
        conn=conn,
        race_ids=race_ids,
        start_date=start_date,
        end_date=end_date,
        feature_version=feature_version,
    )

    race_count = len(target_race_rows)
    entry_count = sum(int(row["entry_count"]) for row in target_race_rows)
    feature_count = len(feature_rows)
    workout_available_count = sum(1 for row in feature_rows if int(row["workout_count_30d"]) > 0)
    workout_coverage_rate = ratio(workout_available_count, entry_count)

    confidence_values = [
        float(row["workout_feature_confidence"])
        for row in feature_rows
        if row["workout_feature_confidence"] is not None
    ]
    avg_confidence = round(sum(confidence_values) / len(confidence_values), 4) if confidence_values else None

    confidence_distribution = counter_to_rows(
        Counter(round(float(row["workout_feature_confidence"]), 1) for row in feature_rows),
        key_name="confidence_bucket",
        sort_key=lambda item: item[0],
    )
    course_type_counts = counter_to_rows(
        Counter((row["latest_course_type"] or "NONE") for row in feature_rows if int(row["workout_count_30d"]) > 0),
        key_name="course_type",
        sort_key=lambda item: (-item[1], item[0]),
    )
    latest_distance_counts = counter_to_rows(
        Counter(str(row["latest_distance"]) for row in feature_rows if row["latest_distance"] is not None),
        key_name="latest_distance_f",
        sort_key=lambda item: (int(item[0]),),
    )

    full_race_coverage = build_race_coverage(target_race_rows, feature_rows)
    race_coverage_total_count = len(full_race_coverage)
    race_coverage: list[dict[str, Any]]
    if summary_only or skip_race_coverage:
        race_coverage = []
    elif limit_race_coverage is not None:
        race_coverage = full_race_coverage[:limit_race_coverage]
    else:
        race_coverage = full_race_coverage

    workout_comment_candidate_count = sum(1 for row in feature_rows if row["workout_comment"])
    workout_supplement_candidate_count = sum(1 for row in feature_rows if build_workout_supplement(map_saved_feature(row)))

    return {
        "db_path": db_path,
        "feature_version": feature_version,
        "race_count": race_count,
        "entry_count": entry_count,
        "feature_count": feature_count,
        "workout_available_count": workout_available_count,
        "workout_coverage_rate": workout_coverage_rate,
        "avg_workout_feature_confidence": avg_confidence,
        "confidence_distribution": confidence_distribution,
        "course_type_counts": course_type_counts,
        "latest_distance_counts": latest_distance_counts,
        "race_coverage": race_coverage,
        "race_coverage_returned_count": len(race_coverage),
        "race_coverage_total_count": race_coverage_total_count,
        "race_coverage_truncated": len(race_coverage) < race_coverage_total_count,
        "workout_comment_candidate_count": workout_comment_candidate_count,
        "workout_supplement_candidate_count": workout_supplement_candidate_count,
        "filter": {
            "race_ids": race_ids,
            "start_date": start_date,
            "end_date": end_date,
        },
    }


def build_target_where_clause(
    race_ids: list[str],
    start_date: str | None,
    end_date: str | None,
) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if race_ids:
        placeholders = ",".join(["?"] * len(race_ids))
        clauses.append(f"r.race_id IN ({placeholders})")
        params.extend(race_ids)
    if start_date is not None:
        clauses.append("r.date >= ?")
        params.append(start_date)
    if end_date is not None:
        clauses.append("r.date <= ?")
        params.append(end_date)

    if not clauses:
        return "", []
    return "WHERE " + " AND ".join(clauses), params


def load_feature_rows(
    conn: sqlite3.Connection,
    race_ids: list[str],
    start_date: str | None,
    end_date: str | None,
    feature_version: str,
) -> list[sqlite3.Row]:
    where_sql, params = build_target_where_clause(race_ids, start_date, end_date)
    return conn.execute(
        f"""
        SELECT
          f.race_id,
          f.horse_id,
          f.latest_workout_date,
          f.days_since_latest_workout,
          f.workout_count_7d,
          f.workout_count_14d,
          f.workout_count_30d,
          f.latest_course_type,
          f.latest_distance,
          f.latest_time,
          f.latest_last_3f,
          f.latest_last_1f,
          f.best_time_30d,
          f.avg_time_30d,
          f.workout_intensity_score,
          f.workout_freshness_score,
          f.workout_feature_confidence,
          f.workout_comment,
          f.feature_version
        FROM runner_feature_workout f
        INNER JOIN races r
          ON r.race_id = f.race_id
        {where_sql}
        AND f.feature_version = ?
        ORDER BY f.race_id, f.horse_id
        """.replace("{where_sql}", where_sql if where_sql else "WHERE 1=1"),
        [*params, feature_version],
    ).fetchall()


def build_race_coverage(
    target_race_rows: list[sqlite3.Row],
    feature_rows: list[sqlite3.Row],
) -> list[dict[str, Any]]:
    feature_by_race: dict[str, list[sqlite3.Row]] = {}
    for row in feature_rows:
        feature_by_race.setdefault(row["race_id"], []).append(row)

    result: list[dict[str, Any]] = []
    for race_row in target_race_rows:
        race_id = race_row["race_id"]
        rows = feature_by_race.get(race_id, [])
        feature_count = len(rows)
        available_count = sum(1 for row in rows if int(row["workout_count_30d"]) > 0)
        confidences = [float(row["workout_feature_confidence"]) for row in rows if row["workout_feature_confidence"] is not None]
        result.append(
            {
                "race_id": race_id,
                "date": race_row["date"],
                "entry_count": int(race_row["entry_count"]),
                "feature_count": feature_count,
                "workout_available_count": available_count,
                "workout_coverage_rate": ratio(available_count, int(race_row["entry_count"])),
                "avg_workout_feature_confidence": (
                    round(sum(confidences) / len(confidences), 4) if confidences else None
                ),
                "workout_comment_candidate_count": sum(1 for row in rows if row["workout_comment"]),
                "workout_supplement_candidate_count": sum(
                    1 for row in rows if build_workout_supplement(map_saved_feature(row))
                ),
            }
        )
    return result


def map_saved_feature(row: sqlite3.Row) -> SavedWorkoutFeature:
    return SavedWorkoutFeature(
        race_id=row["race_id"],
        horse_id=row["horse_id"],
        horse_name=None,
        horse_no=None,
        latest_workout_date=row["latest_workout_date"],
        days_since_latest_workout=row["days_since_latest_workout"],
        workout_count_7d=row["workout_count_7d"],
        workout_count_14d=row["workout_count_14d"],
        workout_count_30d=row["workout_count_30d"],
        latest_course_type=row["latest_course_type"],
        latest_distance=row["latest_distance"],
        latest_time=row["latest_time"],
        latest_last_3f=row["latest_last_3f"],
        latest_last_1f=row["latest_last_1f"],
        best_time_30d=row["best_time_30d"],
        avg_time_30d=row["avg_time_30d"],
        workout_intensity_score=row["workout_intensity_score"],
        workout_freshness_score=row["workout_freshness_score"],
        workout_feature_confidence=row["workout_feature_confidence"],
        workout_comment=row["workout_comment"],
        feature_version=row["feature_version"],
    )


def counter_to_rows(
    counter: Counter[str | float],
    key_name: str,
    sort_key: Any,
) -> list[dict[str, Any]]:
    rows = sorted(counter.items(), key=sort_key)
    return [{key_name: key, "count": count} for key, count in rows]


def ratio(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round(numerator / denominator, 4)


def render_summary(summary: dict[str, Any]) -> str:
    lines = [
        f"db_path: {summary['db_path']}",
        f"feature_version: {summary['feature_version']}",
        f"race_count: {summary['race_count']}",
        f"entry_count: {summary['entry_count']}",
        f"feature_count: {summary['feature_count']}",
        f"workout_available_count: {summary['workout_available_count']}",
        f"workout_coverage_rate: {summary['workout_coverage_rate']}",
        f"avg_workout_feature_confidence: {summary['avg_workout_feature_confidence']}",
        f"workout_comment_candidate_count: {summary['workout_comment_candidate_count']}",
        f"workout_supplement_candidate_count: {summary['workout_supplement_candidate_count']}",
        f"race_coverage_returned_count: {summary['race_coverage_returned_count']}",
        f"race_coverage_total_count: {summary['race_coverage_total_count']}",
        f"race_coverage_truncated: {summary['race_coverage_truncated']}",
        "",
        "confidence_distribution:",
    ]
    for row in summary["confidence_distribution"]:
        lines.append(f"  {row['confidence_bucket']}: {row['count']}")

    lines.append("")
    lines.append("course_type_counts:")
    for row in summary["course_type_counts"]:
        lines.append(f"  {row['course_type']}: {row['count']}")

    lines.append("")
    lines.append("latest_distance_counts:")
    for row in summary["latest_distance_counts"]:
        lines.append(f"  {row['latest_distance_f']}F: {row['count']}")

    if summary["race_coverage"]:
        lines.append("")
        lines.append("race_coverage:")
        for row in summary["race_coverage"]:
            lines.append(
                "  "
                + f"{row['race_id']} date={row['date']} entries={row['entry_count']} "
                + f"features={row['feature_count']} available={row['workout_available_count']} "
                + f"coverage={row['workout_coverage_rate']} avg_conf={row['avg_workout_feature_confidence']} "
                + f"comments={row['workout_comment_candidate_count']} supplements={row['workout_supplement_candidate_count']}"
            )
    return "\n".join(lines)


if __name__ == "__main__":
    main()
