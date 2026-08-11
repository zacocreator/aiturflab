from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Preview saved JRA-VAN quick result snapshots.")
    parser.add_argument("--db-path", required=True)
    parser.add_argument("--race-id", required=True)
    parser.add_argument("--snapshot-id")
    parser.add_argument("--json", action="store_true")
    return parser.parse_args()


def fetch_payload(db_path: str | Path, race_id: str, snapshot_id: str | None = None) -> dict[str, Any]:
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    try:
        if snapshot_id:
            snapshot = connection.execute(
                """
                SELECT *
                  FROM quick_result_snapshots
                 WHERE quick_result_snapshot_id = ?
                   AND race_id = ?
                """,
                (snapshot_id, race_id),
            ).fetchone()
        else:
            snapshot = connection.execute(
                """
                SELECT *
                  FROM quick_result_snapshots
                 WHERE race_id = ?
                 ORDER BY captured_at DESC
                 LIMIT 1
                """,
                (race_id,),
            ).fetchone()

        if snapshot is None:
            return {"race_id": race_id, "snapshot": None, "runners": [], "payouts": []}

        effective_snapshot_id = snapshot["quick_result_snapshot_id"]
        runners = connection.execute(
            """
            SELECT horse_no, horse_id, horse_name, finish_position, finish_position_raw,
                   popularity, win_odds, status
              FROM quick_result_runners
             WHERE quick_result_snapshot_id = ?
               AND race_id = ?
             ORDER BY
               CASE WHEN finish_position IS NULL THEN 999 ELSE finish_position END,
               horse_no
            """,
            (effective_snapshot_id, race_id),
        ).fetchall()
        payouts = connection.execute(
            """
            SELECT bet_type, selection_key, payout, popularity
              FROM quick_result_payouts
             WHERE quick_result_snapshot_id = ?
               AND race_id = ?
             ORDER BY bet_type, selection_key
            """,
            (effective_snapshot_id, race_id),
        ).fetchall()

        return {
            "race_id": race_id,
            "snapshot": dict(snapshot),
            "runners": [dict(row) for row in runners],
            "payouts": [dict(row) for row in payouts],
        }
    finally:
        connection.close()


def print_text(payload: dict[str, Any]) -> None:
    snapshot = payload["snapshot"]
    if snapshot is None:
        print(f"race_id: {payload['race_id']}")
        print("quick result snapshot: not found")
        return

    print(f"race_id: {payload['race_id']}")
    print(f"snapshot_id: {snapshot['quick_result_snapshot_id']}")
    print(f"source: {snapshot['source_name']}")
    print(f"captured_at: {snapshot['captured_at']}")
    print(f"status: {snapshot['status']}")
    print()
    print("finish_position,horse_no,horse_name,popularity,win_odds,status")
    for row in payload["runners"]:
        print(
            f"{row['finish_position']},{row['horse_no']},{row['horse_name']},"
            f"{row['popularity']},{row['win_odds']},{row['status']}"
        )
    print()
    print("bet_type,selection_key,payout")
    for row in payload["payouts"]:
        print(f"{row['bet_type']},{row['selection_key']},{row['payout']}")


def main() -> None:
    args = parse_args()
    payload = fetch_payload(args.db_path, args.race_id, args.snapshot_id)
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print_text(payload)


if __name__ == "__main__":
    main()
