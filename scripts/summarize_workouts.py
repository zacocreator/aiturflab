from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from typing import Any


TOTAL_COLUMNS = [f"total_{f}f" for f in range(10, 1, -1)]
LAP_COLUMNS = ["lap_3f", "lap_2f", "lap_1f"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Summarize workouts table with SQL-heavy aggregates.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_workout_backfill.db",
        help="SQLite database path",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    conn = sqlite3.connect(args.db_path)
    conn.row_factory = sqlite3.Row
    try:
        summary = build_summary(conn, args.db_path)
        if args.json:
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        else:
            print(render_summary(summary))
    finally:
        conn.close()


def build_summary(conn: sqlite3.Connection, db_path: str) -> dict[str, Any]:
    total_rows = scalar(conn, "SELECT COUNT(*) FROM workouts")

    training_type_counts = query_dicts(
        conn,
        """
        SELECT training_type, COUNT(*) AS row_count
        FROM workouts
        GROUP BY training_type
        ORDER BY row_count DESC, training_type
        """,
    )
    training_type_ranges = query_dicts(
        conn,
        """
        SELECT
          training_type,
          MIN(training_date) AS min_training_date,
          MAX(training_date) AS max_training_date
        FROM workouts
        GROUP BY training_type
        ORDER BY training_type
        """,
    )
    training_type_horse_counts = query_dicts(
        conn,
        """
        SELECT training_type, COUNT(DISTINCT horse_id) AS horse_id_count
        FROM workouts
        GROUP BY training_type
        ORDER BY training_type
        """,
    )
    year_counts = query_dicts(
        conn,
        """
        SELECT substr(training_date, 1, 4) AS year, COUNT(*) AS row_count
        FROM workouts
        GROUP BY substr(training_date, 1, 4)
        ORDER BY year
        """,
    )
    month_counts = query_dicts(
        conn,
        """
        SELECT substr(training_date, 1, 7) AS month, COUNT(*) AS row_count
        FROM workouts
        GROUP BY substr(training_date, 1, 7)
        ORDER BY month
        """,
    )

    total_metrics = [build_numeric_metric(conn, total_rows, column) for column in TOTAL_COLUMNS]
    lap_metrics = [build_numeric_metric(conn, total_rows, column) for column in LAP_COLUMNS]

    return {
        "db_path": db_path,
        "total_rows": total_rows,
        "training_type_counts": training_type_counts,
        "training_type_date_ranges": training_type_ranges,
        "training_type_horse_counts": training_type_horse_counts,
        "year_counts": year_counts,
        "month_counts": month_counts,
        "total_metrics": total_metrics,
        "lap_metrics": lap_metrics,
    }


def build_numeric_metric(conn: sqlite3.Connection, total_rows: int, column: str) -> dict[str, Any]:
    row = conn.execute(
        f"""
        SELECT
          SUM(CASE WHEN {column} > 0 THEN 1 ELSE 0 END) AS positive_count,
          SUM(CASE WHEN {column} = 0 THEN 1 ELSE 0 END) AS zero_count
        FROM workouts
        """
    ).fetchone()
    positive_count = int(row["positive_count"] or 0)
    zero_count = int(row["zero_count"] or 0)
    return {
        "column": column,
        "positive_count": positive_count,
        "positive_rate": ratio(positive_count, total_rows),
        "zero_count": zero_count,
        "zero_rate": ratio(zero_count, total_rows),
    }


def query_dicts(conn: sqlite3.Connection, sql: str) -> list[dict[str, Any]]:
    return [dict(row) for row in conn.execute(sql).fetchall()]


def scalar(conn: sqlite3.Connection, sql: str) -> int:
    return int(conn.execute(sql).fetchone()[0])


def ratio(count: int, total: int) -> float:
    if total == 0:
        return 0.0
    return round(count / total, 4)


def render_summary(summary: dict[str, Any]) -> str:
    lines = [
        f"db_path: {summary['db_path']}",
        f"total_rows: {summary['total_rows']}",
        "",
        "training_type_counts:",
    ]
    for row in summary["training_type_counts"]:
        lines.append(f"  {row['training_type']}: {row['row_count']}")

    lines.append("")
    lines.append("training_type_date_ranges:")
    for row in summary["training_type_date_ranges"]:
        lines.append(
            f"  {row['training_type']}: {row['min_training_date']} -> {row['max_training_date']}"
        )

    lines.append("")
    lines.append("training_type_horse_counts:")
    for row in summary["training_type_horse_counts"]:
        lines.append(f"  {row['training_type']}: {row['horse_id_count']}")

    lines.append("")
    lines.append("year_counts:")
    for row in summary["year_counts"]:
        lines.append(f"  {row['year']}: {row['row_count']}")

    lines.append("")
    lines.append("month_counts:")
    for row in summary["month_counts"]:
        lines.append(f"  {row['month']}: {row['row_count']}")

    lines.append("")
    lines.append("total_metrics:")
    for row in summary["total_metrics"]:
        lines.append(
            f"  {row['column']}: positive={row['positive_count']} ({row['positive_rate']}) "
            f"zero={row['zero_count']} ({row['zero_rate']})"
        )

    lines.append("")
    lines.append("lap_metrics:")
    for row in summary["lap_metrics"]:
        lines.append(
            f"  {row['column']}: positive={row['positive_count']} ({row['positive_rate']}) "
            f"zero={row['zero_count']} ({row['zero_rate']})"
        )

    return "\n".join(lines)


if __name__ == "__main__":
    main()
