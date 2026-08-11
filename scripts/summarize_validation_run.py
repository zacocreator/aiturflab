from __future__ import annotations

import argparse
import json
import sqlite3
from typing import Any


MARK_NAME_MAP = {
    "\u25ce": "honmei",
    "\u25cb": "taikou",
    "\u25b2": "value",
    "\u25b3": "delta",
    "\u2606": "star",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Summarize one saved validation run.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path",
    )
    parser.add_argument("--validation-run-id", required=True)
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    conn = sqlite3.connect(args.db_path)
    conn.row_factory = sqlite3.Row
    try:
        summary = summarize_validation_run(conn, args.validation_run_id)
        if args.json:
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        else:
            print(render_summary(summary))
    finally:
        conn.close()


def summarize_validation_run(conn: sqlite3.Connection, validation_run_id: str) -> dict[str, Any]:
    run_row = conn.execute(
        """
        SELECT
          validation_run_id,
          prediction_run_id,
          validation_version,
          status,
          created_at,
          started_at,
          finished_at,
          error_message
        FROM validation_runs
        WHERE validation_run_id = ?
        """,
        [validation_run_id],
    ).fetchone()
    if run_row is None:
        raise SystemExit("Validation run not found.")

    race_agg = conn.execute(
        """
        SELECT
          COUNT(*) AS race_count,
          COALESCE(SUM(top_pick_hit_win), 0) AS top_pick_win_count,
          COALESCE(SUM(top_pick_hit_place), 0) AS top_pick_place_count,
          AVG(
            CAST(json_extract(marks_hit_summary, '$.marked_horses_in_top3') AS REAL)
          ) AS marked_horses_in_top3_avg
        FROM validation_race_results
        WHERE validation_run_id = ?
        """,
        [validation_run_id],
    ).fetchone()

    horse_count = int(
        conn.execute(
            "SELECT COUNT(*) FROM validation_horse_results WHERE validation_run_id = ?",
            [validation_run_id],
        ).fetchone()[0]
    )

    mark_rows = conn.execute(
        """
        SELECT
          mark,
          COUNT(*) AS count,
          COALESCE(SUM(hit_win), 0) AS win_count,
          COALESCE(SUM(hit_place), 0) AS place_count
        FROM validation_horse_results
        WHERE validation_run_id = ?
          AND mark IS NOT NULL
        GROUP BY mark
        ORDER BY count DESC, mark
        """,
        [validation_run_id],
    ).fetchall()

    race_count = int(race_agg["race_count"])
    top_pick_win_count = int(race_agg["top_pick_win_count"])
    top_pick_place_count = int(race_agg["top_pick_place_count"])

    return {
        "validation_run_id": run_row["validation_run_id"],
        "prediction_run_id": run_row["prediction_run_id"],
        "validation_version": run_row["validation_version"],
        "status": run_row["status"],
        "created_at": run_row["created_at"],
        "started_at": run_row["started_at"],
        "finished_at": run_row["finished_at"],
        "error_message": run_row["error_message"],
        "race_count": race_count,
        "horse_count": horse_count,
        "top_pick_win_count": top_pick_win_count,
        "top_pick_place_count": top_pick_place_count,
        "top_pick_win_rate": ratio(top_pick_win_count, race_count),
        "top_pick_place_rate": ratio(top_pick_place_count, race_count),
        "marked_horses_in_top3_avg": rounded_float(race_agg["marked_horses_in_top3_avg"]),
        "mark_stats": [build_mark_summary(row) for row in mark_rows],
    }


def build_mark_summary(row: sqlite3.Row) -> dict[str, Any]:
    mark = row["mark"]
    count = int(row["count"])
    win_count = int(row["win_count"])
    place_count = int(row["place_count"])
    return {
        "mark": mark,
        "mark_name": MARK_NAME_MAP.get(mark),
        "mark_unicode_escape": mark.encode("unicode_escape").decode(),
        "count": count,
        "win_count": win_count,
        "place_count": place_count,
        "win_rate": ratio(win_count, count),
        "place_rate": ratio(place_count, count),
    }


def render_summary(summary: dict[str, Any]) -> str:
    lines = [
        f"validation_run_id: {summary['validation_run_id']}",
        f"prediction_run_id: {summary['prediction_run_id']}",
        f"validation_version: {summary['validation_version']}",
        f"status: {summary['status']}",
        f"race_count: {summary['race_count']}",
        f"horse_count: {summary['horse_count']}",
        f"top_pick_win_count: {summary['top_pick_win_count']}",
        f"top_pick_place_count: {summary['top_pick_place_count']}",
        f"top_pick_win_rate: {summary['top_pick_win_rate']}",
        f"top_pick_place_rate: {summary['top_pick_place_rate']}",
        f"marked_horses_in_top3_avg: {summary['marked_horses_in_top3_avg']}",
        "",
        "mark_stats:",
    ]
    for row in summary["mark_stats"]:
        lines.append(
            "  "
            + f"{row['mark_name']} ({row['mark_unicode_escape']}) "
            + f"count={row['count']} win={row['win_count']} place={row['place_count']} "
            + f"win_rate={row['win_rate']} place_rate={row['place_rate']}"
        )
    return "\n".join(lines)


def ratio(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round(numerator / denominator, 4)


def rounded_float(value: object) -> float | None:
    if value is None:
        return None
    return round(float(value), 4)


if __name__ == "__main__":
    main()
