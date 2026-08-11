from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from typing import Any


PRIMARY_KEY_JOIN = """
  s.training_type = t.training_type
  AND s.horse_id = t.horse_id
  AND s.training_date = t.training_date
  AND (
    (s.training_time = t.training_time)
    OR (s.training_time IS NULL AND t.training_time IS NULL)
  )
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Dry-run or merge workouts from source DB into target DB.")
    parser.add_argument("--source-db", required=True, help="Source SQLite database path")
    parser.add_argument("--target-db", required=True, help="Target SQLite database path")
    parser.add_argument("--execute", action="store_true", help="Execute INSERT OR IGNORE merge")
    parser.add_argument(
        "--batch-size",
        type=int,
        default=50000,
        help="Batch size for execute mode. Dry-run ignores this.",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    source_db = str(Path(args.source_db).resolve())
    target_db = str(Path(args.target_db).resolve())
    if source_db.lower() == target_db.lower():
        raise SystemExit("source and target DB paths must be different.")

    conn = sqlite3.connect(target_db)
    conn.row_factory = sqlite3.Row
    try:
        result = merge_or_dry_run(
            conn=conn,
            source_db=source_db,
            target_db=target_db,
            execute=args.execute,
            batch_size=args.batch_size,
        )
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(render_result(result))
    finally:
        conn.close()


def merge_or_dry_run(
    conn: sqlite3.Connection,
    source_db: str,
    target_db: str,
    execute: bool,
    batch_size: int,
) -> dict[str, Any]:
    conn.execute("ATTACH DATABASE ? AS source_db", [source_db])
    try:
        source_count = scalar(conn, "SELECT COUNT(*) FROM source_db.workouts")
        target_before_count = scalar(conn, "SELECT COUNT(*) FROM main.workouts")
        duplicate_count = scalar(
            conn,
            f"""
            SELECT COUNT(*)
            FROM source_db.workouts s
            INNER JOIN main.workouts t
              ON {PRIMARY_KEY_JOIN}
            """,
        )
        insert_candidate_count = source_count - duplicate_count

        result: dict[str, Any] = {
            "source_db": source_db,
            "target_db": target_db,
            "source_workouts_count": source_count,
            "target_workouts_count_before": target_before_count,
            "duplicate_key_count": duplicate_count,
            "insert_candidate_count": insert_candidate_count,
            "mode": "execute" if execute else "dry-run",
        }

        if execute:
            offset = 0
            while True:
                rows = conn.execute(
                    f"""
                    SELECT
                      training_type,
                      horse_id,
                      training_date,
                      training_time,
                      training_center,
                      course,
                      course_around,
                      total_10f,
                      lap_10f,
                      total_9f,
                      lap_9f,
                      total_8f,
                      lap_8f,
                      total_7f,
                      lap_7f,
                      total_6f,
                      lap_6f,
                      total_5f,
                      lap_5f,
                      total_4f,
                      lap_4f,
                      total_3f,
                      lap_3f,
                      total_2f,
                      lap_2f,
                      lap_1f,
                      fetched_at
                    FROM source_db.workouts
                    ORDER BY training_type, horse_id, training_date, training_time
                    LIMIT {batch_size} OFFSET {offset}
                    """
                ).fetchall()
                if not rows:
                    break

                conn.execute("BEGIN")
                try:
                    conn.executemany(
                        """
                        INSERT OR IGNORE INTO workouts VALUES (
                          ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                        )
                        """,
                        rows,
                    )
                    conn.commit()
                except Exception:
                    conn.rollback()
                    raise

                offset += len(rows)

            target_after_count = scalar(conn, "SELECT COUNT(*) FROM main.workouts")
            inserted_count = target_after_count - target_before_count
            result["target_workouts_count_after"] = target_after_count
            result["inserted_count"] = inserted_count
            result["batch_size"] = batch_size

        return result
    finally:
        conn.execute("DETACH DATABASE source_db")


def scalar(conn: sqlite3.Connection, sql: str) -> int:
    return int(conn.execute(sql).fetchone()[0])


def render_result(result: dict[str, Any]) -> str:
    lines = [
        f"mode: {result['mode']}",
        f"source_db: {result['source_db']}",
        f"target_db: {result['target_db']}",
        f"source_workouts_count: {result['source_workouts_count']}",
        f"target_workouts_count_before: {result['target_workouts_count_before']}",
        f"duplicate_key_count: {result['duplicate_key_count']}",
        f"insert_candidate_count: {result['insert_candidate_count']}",
    ]
    if "target_workouts_count_after" in result:
        lines.append(f"target_workouts_count_after: {result['target_workouts_count_after']}")
        lines.append(f"inserted_count: {result['inserted_count']}")
    return "\n".join(lines)


if __name__ == "__main__":
    main()
