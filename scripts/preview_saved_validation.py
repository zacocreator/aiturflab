from __future__ import annotations

import argparse
import json
import sqlite3

MARK_NAME_MAP = {
    "\u25ce": "honmei",
    "\u25cb": "taikou",
    "\u25b2": "value",
    "\u25b3": "delta",
    "\u2606": "star",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Preview one saved validation run from SQLite.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path",
    )
    parser.add_argument("--validation-run-id", required=True)
    parser.add_argument("--race-limit", type=int, default=10)
    parser.add_argument("--horse-limit", type=int, default=20)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    conn = sqlite3.connect(args.db_path)
    conn.row_factory = sqlite3.Row
    try:
        validation_run = load_validation_run(conn, args.validation_run_id)
        race_results = load_race_results(conn, args.validation_run_id, args.race_limit)
        horse_results = load_horse_results(conn, args.validation_run_id, args.horse_limit)
        print(
            json.dumps(
                {
                    "validation_run": dict(validation_run),
                    "race_results": [map_race_result(row) for row in race_results],
                    "horse_results": [map_horse_result(row) for row in horse_results],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    finally:
        conn.close()


def load_validation_run(conn: sqlite3.Connection, validation_run_id: str) -> sqlite3.Row:
    row = conn.execute(
        """
        SELECT
          validation_run_id,
          prediction_run_id,
          validation_version,
          target_prediction_version,
          target_feature_version,
          run_mode,
          status,
          started_at,
          finished_at,
          error_message,
          created_at,
          updated_at
        FROM validation_runs
        WHERE validation_run_id = ?
        """,
        [validation_run_id],
    ).fetchone()
    if row is None:
        raise SystemExit("Saved validation run not found.")
    return row


def load_race_results(
    conn: sqlite3.Connection, validation_run_id: str, race_limit: int
) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT
          validation_run_id,
          race_id,
          prediction_run_id,
          agent_id,
          top_pick_horse_id,
          top_pick_finish_position,
          top_pick_hit_win,
          top_pick_hit_place,
          marks_hit_summary,
          total_stake,
          total_payout,
          return_rate,
          result_summary,
          validation_comment,
          validation_version,
          created_at
        FROM validation_race_results
        WHERE validation_run_id = ?
        ORDER BY race_id
        LIMIT ?
        """,
        [validation_run_id, race_limit],
    ).fetchall()


def load_horse_results(
    conn: sqlite3.Connection, validation_run_id: str, horse_limit: int
) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT
          validation_run_id,
          race_id,
          prediction_run_id,
          agent_id,
          horse_id,
          mark,
          predicted_rank,
          actual_finish_position,
          popularity,
          win_odds,
          hit_win,
          hit_place,
          evaluation_result,
          validation_version,
          created_at
        FROM validation_horse_results
        WHERE validation_run_id = ?
        ORDER BY race_id, predicted_rank, horse_id
        LIMIT ?
        """,
        [validation_run_id, horse_limit],
    ).fetchall()


def map_race_result(row: sqlite3.Row) -> dict[str, object]:
    result = dict(row)
    marks_hit_summary = parse_json_object(result.get("marks_hit_summary"))
    winner_mark = marks_hit_summary.get("winner_mark")
    marks_hit_summary["winner_mark_name"] = MARK_NAME_MAP.get(winner_mark)
    result["marks_hit_summary_json"] = marks_hit_summary
    return result


def map_horse_result(row: sqlite3.Row) -> dict[str, object]:
    result = dict(row)
    mark = result.get("mark")
    result["mark_name"] = MARK_NAME_MAP.get(mark)
    result["mark_unicode_escape"] = "" if mark is None else mark.encode("unicode_escape").decode()
    return result


def parse_json_object(value: object) -> dict[str, object]:
    if not isinstance(value, str) or not value:
        return {}
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


if __name__ == "__main__":
    main()
