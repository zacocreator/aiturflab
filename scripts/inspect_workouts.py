from __future__ import annotations

import argparse
import json
import sqlite3
from typing import Any


TOTAL_COLUMNS = [f"total_{f}f" for f in range(10, 1, -1)]
LAP_COLUMNS = ["lap_3f", "lap_2f", "lap_1f"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Inspect raw workouts table in SQLite.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_workout_test.db",
        help="SQLite database path",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    parser.add_argument("--sample-limit", type=int, default=10, help="Top representative values to show")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    conn = sqlite3.connect(args.db_path)
    conn.row_factory = sqlite3.Row
    try:
        summary = build_summary(conn, sample_limit=args.sample_limit)
        if args.json:
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        else:
            print(render_summary(summary))
    finally:
        conn.close()


def build_summary(conn: sqlite3.Connection, sample_limit: int) -> dict[str, Any]:
    row_count = scalar(conn, "SELECT COUNT(*) FROM workouts")
    training_type_counts = query_dicts(
        conn,
        """
        SELECT training_type, COUNT(*) AS count
        FROM workouts
        GROUP BY training_type
        ORDER BY count DESC, training_type
        """,
    )
    min_max = conn.execute(
        "SELECT MIN(training_date) AS min_training_date, MAX(training_date) AS max_training_date FROM workouts"
    ).fetchone()
    horse_count = scalar(conn, "SELECT COUNT(DISTINCT horse_id) FROM workouts")

    total_fill_rates = {
        column: build_fill_rate(conn, "workouts", column)
        for column in TOTAL_COLUMNS
    }
    lap_fill_rates = {
        column: build_fill_rate(conn, "workouts", column)
        for column in LAP_COLUMNS
    }

    representative_course = query_dicts(
        conn,
        f"""
        SELECT course, COUNT(*) AS count
        FROM workouts
        WHERE course IS NOT NULL AND TRIM(course) <> ''
        GROUP BY course
        ORDER BY count DESC, course
        LIMIT {sample_limit}
        """,
    )
    representative_course_around = query_dicts(
        conn,
        f"""
        SELECT course_around, COUNT(*) AS count
        FROM workouts
        WHERE course_around IS NOT NULL AND TRIM(course_around) <> ''
        GROUP BY course_around
        ORDER BY count DESC, course_around
        LIMIT {sample_limit}
        """,
    )

    training_type_fill_rates = []
    for training_type in [row["training_type"] for row in training_type_counts]:
        training_type_fill_rates.append(
            {
                "training_type": training_type,
                "row_count": scalar(
                    conn,
                    "SELECT COUNT(*) FROM workouts WHERE training_type = ?",
                    [training_type],
                ),
                "total_fill_rates": {
                    column: build_fill_rate(
                        conn,
                        "workouts",
                        column,
                        "training_type = ?",
                        [training_type],
                    )
                    for column in TOTAL_COLUMNS
                },
                "lap_fill_rates": {
                    column: build_fill_rate(
                        conn,
                        "workouts",
                        column,
                        "training_type = ?",
                        [training_type],
                    )
                    for column in LAP_COLUMNS
                },
            }
        )

    sample_rows = query_dicts(
        conn,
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
          total_9f,
          total_8f,
          total_7f,
          total_6f,
          total_5f,
          total_4f,
          total_3f,
          total_2f,
          lap_3f,
          lap_2f,
          lap_1f
        FROM workouts
        ORDER BY training_date DESC, horse_id
        LIMIT {sample_limit}
        """,
    )

    return {
        "workouts_row_count": row_count,
        "training_type_counts": training_type_counts,
        "training_date_min": min_max["min_training_date"],
        "training_date_max": min_max["max_training_date"],
        "horse_id_count": horse_count,
        "total_fill_rates": total_fill_rates,
        "lap_fill_rates": lap_fill_rates,
        "representative_course_values": representative_course,
        "representative_course_around_values": representative_course_around,
        "training_type_fill_rates": training_type_fill_rates,
        "sample_rows": sample_rows,
    }


def build_fill_rate(
    conn: sqlite3.Connection,
    table: str,
    column: str,
    where_clause: str | None = None,
    params: list[Any] | None = None,
) -> dict[str, Any]:
    params = params or []
    where_sql = f"WHERE {where_clause}" if where_clause else ""
    total = scalar(conn, f"SELECT COUNT(*) FROM {table} {where_sql}", params)
    non_null = scalar(
        conn,
        f"SELECT COUNT(*) FROM {table} {where_sql} {'AND' if where_clause else 'WHERE'} {column} IS NOT NULL",
        params,
    )
    return {
        "non_null_count": non_null,
        "fill_rate": 0.0 if total == 0 else round(non_null / total, 4),
    }


def query_dicts(conn: sqlite3.Connection, sql: str, params: list[Any] | None = None) -> list[dict[str, Any]]:
    return [dict(row) for row in conn.execute(sql, params or []).fetchall()]


def scalar(conn: sqlite3.Connection, sql: str, params: list[Any] | None = None) -> int:
    return int(conn.execute(sql, params or []).fetchone()[0])


def render_summary(summary: dict[str, Any]) -> str:
    lines = [
        f"workouts_row_count: {summary['workouts_row_count']}",
        f"training_date_min: {summary['training_date_min']}",
        f"training_date_max: {summary['training_date_max']}",
        f"horse_id_count: {summary['horse_id_count']}",
        "",
        "training_type_counts:",
    ]
    for row in summary["training_type_counts"]:
        lines.append(f"  {row['training_type']}: {row['count']}")

    lines.append("")
    lines.append("total_fill_rates:")
    for column, stats in summary["total_fill_rates"].items():
        lines.append(f"  {column}: non_null={stats['non_null_count']} fill_rate={stats['fill_rate']}")

    lines.append("")
    lines.append("lap_fill_rates:")
    for column, stats in summary["lap_fill_rates"].items():
        lines.append(f"  {column}: non_null={stats['non_null_count']} fill_rate={stats['fill_rate']}")

    lines.append("")
    lines.append("representative_course_values:")
    for row in summary["representative_course_values"]:
        lines.append(f"  {row['course']}: {row['count']}")

    lines.append("")
    lines.append("representative_course_around_values:")
    for row in summary["representative_course_around_values"]:
        lines.append(f"  {row['course_around']}: {row['count']}")

    lines.append("")
    lines.append("training_type_fill_rates:")
    for row in summary["training_type_fill_rates"]:
        lines.append(f"  {row['training_type']} row_count={row['row_count']}")
        for column, stats in row["total_fill_rates"].items():
            lines.append(f"    {column}: non_null={stats['non_null_count']} fill_rate={stats['fill_rate']}")
        for column, stats in row["lap_fill_rates"].items():
            lines.append(f"    {column}: non_null={stats['non_null_count']} fill_rate={stats['fill_rate']}")

    return "\n".join(lines)


if __name__ == "__main__":
    main()
