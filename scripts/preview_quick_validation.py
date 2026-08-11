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
    parser = argparse.ArgumentParser(description="Preview one saved quick validation run.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path",
    )
    parser.add_argument("--quick-validation-run-id", required=True)
    parser.add_argument("--json", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    payload = load_payload(args.db_path, args.quick_validation_run_id)
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print_text(payload)


def load_payload(db_path: str, quick_validation_run_id: str) -> dict[str, Any]:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        run = conn.execute(
            """
            SELECT *
              FROM quick_validation_runs
             WHERE quick_validation_run_id = ?
            """,
            [quick_validation_run_id],
        ).fetchone()
        if run is None:
            raise SystemExit("quick_validation_run not found.")

        result = conn.execute(
            """
            SELECT *
              FROM quick_validation_results
             WHERE quick_validation_run_id = ?
            """,
            [quick_validation_run_id],
        ).fetchone()

        runners = conn.execute(
            """
            SELECT horse_no, horse_id, horse_name, finish_position, popularity, win_odds
              FROM quick_result_runners
             WHERE quick_result_snapshot_id = ?
               AND race_id = ?
             ORDER BY
               CASE WHEN finish_position IS NULL THEN 999 ELSE finish_position END,
               horse_no
            """,
            [run["quick_result_snapshot_id"], run["race_id"]],
        ).fetchall()

        predictions = conn.execute(
            """
            SELECT ap.horse_id, COALESCE(e.horse_no, rc.horse_no) AS horse_no, ap.mark,
                   ap.predicted_rank, ap.confidence, ap.evaluation_summary
              FROM agent_predictions ap
              LEFT JOIN entries e
                ON e.race_id = ap.race_id
               AND e.horse_id = ap.horse_id
              LEFT JOIN racecard_entries rc
                ON rc.race_id = ap.race_id
               AND rc.horse_id = ap.horse_id
             WHERE ap.prediction_run_id = ?
               AND ap.race_id = ?
             ORDER BY ap.predicted_rank, COALESCE(e.horse_no, rc.horse_no), ap.horse_id
            """,
            [run["prediction_run_id"], run["race_id"]],
        ).fetchall()

        result_dict = None if result is None else dict(result)
        if result_dict is not None:
            result_dict["marks_hit_summary"] = parse_json_object(result_dict.get("marks_hit_summary_json"))
            winner_mark = result_dict.get("winner_mark")
            result_dict["winner_mark_name"] = MARK_NAME_MAP.get(winner_mark)
            result_dict["winner_mark_unicode_escape"] = (
                "" if winner_mark is None else str(winner_mark).encode("unicode_escape").decode()
            )

        return {
            "quick_validation_run": dict(run),
            "quick_validation_result": result_dict,
            "predictions": [map_prediction(row) for row in predictions],
            "quick_result_runners": [dict(row) for row in runners],
        }
    finally:
        conn.close()


def map_prediction(row: sqlite3.Row) -> dict[str, Any]:
    result = dict(row)
    mark = result.get("mark")
    result["mark_name"] = MARK_NAME_MAP.get(mark)
    result["mark_unicode_escape"] = "" if mark is None else str(mark).encode("unicode_escape").decode()
    return result


def parse_json_object(value: object) -> dict[str, Any]:
    if not isinstance(value, str) or not value:
        return {}
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def print_text(payload: dict[str, Any]) -> None:
    run = payload["quick_validation_run"]
    result = payload["quick_validation_result"]
    print(f"quick_validation_run_id: {run['quick_validation_run_id']}")
    print(f"prediction_run_id: {run['prediction_run_id']}")
    print(f"quick_result_snapshot_id: {run['quick_result_snapshot_id']}")
    print(f"race_id: {run['race_id']}")
    print(f"status: {run['status']}")
    if result:
        print(f"summary: {result['quick_review_summary']}")
        print(f"top_pick_finish: {result['top_pick_finish_position']}")
        print(f"top_pick_win: {result['top_pick_win']}")
        print(f"top_pick_place: {result['top_pick_place']}")
        print(f"marked_horses_in_top3: {result['marked_horses_in_top3']}")
        print(f"winner_mark: {result['winner_mark']} ({result['winner_mark_name']})")
    print()
    print("predicted_rank,mark,mark_name,horse_no,horse_id")
    for row in payload["predictions"]:
        print(f"{row['predicted_rank']},{row['mark']},{row['mark_name']},{row['horse_no']},{row['horse_id']}")
    print()
    print("finish_position,horse_no,horse_name,popularity,win_odds")
    for row in payload["quick_result_runners"]:
        print(f"{row['finish_position']},{row['horse_no']},{row['horse_name']},{row['popularity']},{row['win_odds']}")


if __name__ == "__main__":
    main()
