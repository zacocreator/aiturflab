from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.features.workout import FEATURE_VERSION, RunnerFeatureWorkoutGenerator


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate runner_feature_workout for target race ids.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_phase2_workout_feature_test.db",
        help="SQLite database path",
    )
    parser.add_argument("--race-id", action="append", default=[], help="Target race id. Repeatable.")
    parser.add_argument("--start-date", default=None, help="Target race start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", default=None, help="Target race end date (YYYY-MM-DD)")
    parser.add_argument("--race-batch-size", type=int, default=200, help="Race batch size for range mode")
    parser.add_argument("--feature-version", default=FEATURE_VERSION)
    parser.add_argument("--feature-run-id", default=None)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    race_ids = resolve_race_ids(
        db_path=args.db_path,
        explicit_race_ids=args.race_id,
        start_date=args.start_date,
        end_date=args.end_date,
    )
    if not race_ids:
        raise SystemExit("No target races found. Specify --race-id or --start-date/--end-date.")

    generator = RunnerFeatureWorkoutGenerator(args.db_path)
    row_count = 0
    batches = chunked(race_ids, args.race_batch_size)
    for batch in batches:
        row_count += generator.generate_for_race_ids(
            race_ids=batch,
            feature_version=args.feature_version,
            feature_run_id=args.feature_run_id,
        )
    print(
        json.dumps(
            {
                "db_path": args.db_path,
                "race_ids": race_ids if len(race_ids) <= 20 else race_ids[:20],
                "race_id_count": len(race_ids),
                "range": {
                    "start_date": args.start_date,
                    "end_date": args.end_date,
                },
                "race_batch_size": args.race_batch_size,
                "feature_version": args.feature_version,
                "feature_run_id": args.feature_run_id,
                "row_count": row_count,
            },
            ensure_ascii=False,
        )
    )


def resolve_race_ids(
    db_path: str,
    explicit_race_ids: list[str],
    start_date: str | None,
    end_date: str | None,
) -> list[str]:
    if explicit_race_ids:
        return explicit_race_ids

    clauses: list[str] = []
    params: list[str] = []
    if start_date is not None:
        clauses.append("date >= ?")
        params.append(start_date)
    if end_date is not None:
        clauses.append("date <= ?")
        params.append(end_date)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute(
            f"""
            SELECT race_id
            FROM races
            {where_sql}
            ORDER BY date, race_id
            """,
            params,
        ).fetchall()
    finally:
        conn.close()
    return [row[0] for row in rows]


def chunked(items: list[str], chunk_size: int) -> list[list[str]]:
    if chunk_size <= 0:
        raise SystemExit("--race-batch-size must be greater than 0.")
    return [items[index : index + chunk_size] for index in range(0, len(items), chunk_size)]


if __name__ == "__main__":
    main()
