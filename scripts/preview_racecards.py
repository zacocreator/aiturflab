from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.common.sqlite_connection import sqlite_connection
from src.core.repositories.racecard_repository import RacecardRepository
from src.core.repositories.race_repository import RaceRepository
from src.core.repositories.runner_repository import RunnerRepository


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Preview saved race cards from Core DB.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path.",
    )
    parser.add_argument("--start-date", default=None, help="Race date from yyyy-MM-dd.")
    parser.add_argument("--end-date", default=None, help="Race date to yyyy-MM-dd.")
    parser.add_argument("--race-id", action="append", default=[], help="Target race_id. Repeatable.")
    parser.add_argument("--unresulted-only", action="store_true", help="Only show races without result rows.")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--json", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    payload = build_preview(
        db_path=args.db_path,
        start_date=args.start_date,
        end_date=args.end_date,
        race_ids=args.race_id,
        unresulted_only=args.unresulted_only,
        limit=args.limit,
    )
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print_text(payload)


def build_preview(
    *,
    db_path: str,
    start_date: str | None,
    end_date: str | None,
    race_ids: list[str],
    unresulted_only: bool,
    limit: int,
) -> dict[str, Any]:
    race_repository = RaceRepository(db_path)
    racecard_repository = RacecardRepository(db_path)
    runner_repository = RunnerRepository(db_path)

    if race_ids:
        races = [race for race_id in race_ids if (race := race_repository.get_race(race_id)) is not None]
    else:
        if start_date is None or end_date is None:
            raise SystemExit("--start-date and --end-date are required when --race-id is not specified.")
        races = race_repository.list_races(start_date, end_date, limit=limit)

    racecards = []
    for race in races:
        racecard_rows = racecard_repository.list_latest_entries_by_race(race.race_id)
        if racecard_rows is None:
            source = "entries"
            snapshot = None
            runners = [
                {
                    "horse_no": runner.horse_no,
                    "frame_no": runner.frame_no,
                    "horse_id": runner.horse_id,
                    "horse_name": runner.horse_name,
                    "jockey_name": runner.jockey_name,
                    "trainer_name": runner.trainer_name,
                    "age": runner.age,
                    "sex_code": runner.sex_code,
                    "carried_weight": runner.carried_weight,
                    "body_weight": runner.body_weight,
                    "body_weight_diff": runner.body_weight_diff,
                    "status": runner.status,
                    "popularity": runner.popularity,
                    "win_odds": runner.win_odds,
                }
                for runner in runner_repository.list_runners_by_race(race.race_id)
            ]
        else:
            source = "racecard_entries"
            snapshot, entries = racecard_rows
            runners = [
                {
                    "horse_no": entry.horse_no,
                    "frame_no": entry.frame_no,
                    "horse_id": entry.horse_id,
                    "horse_name": entry.horse_name,
                    "jockey_name": entry.jockey_name,
                    "trainer_name": entry.trainer_name,
                    "age": entry.age,
                    "sex_code": entry.sex_code,
                    "carried_weight": entry.carried_weight,
                    "body_weight": None,
                    "body_weight_diff": None,
                    "status": entry.entry_status,
                    "popularity": None,
                    "win_odds": None,
                }
                for entry in entries
            ]
        result_count = count_results(db_path, race.race_id)
        if unresulted_only and result_count > 0:
            continue
        racecards.append(
            {
                "race": {
                    "race_id": race.race_id,
                    "date": race.date,
                    "course_name": race.course_name,
                    "race_no": race.race_no,
                    "race_name": race.race_name,
                    "surface": race.surface,
                    "distance": race.distance,
                    "track_condition": race.track_condition,
                    "post_time": race.post_time,
                    "field_size": race.field_size,
                },
                "source": source,
                "snapshot": None
                if snapshot is None
                else {
                    "snapshot_id": snapshot.snapshot_id,
                    "source_dataspec": snapshot.source_dataspec,
                    "source_record_types": snapshot.source_record_types,
                    "captured_at": snapshot.captured_at,
                    "jv_from_time": snapshot.jv_from_time,
                    "jv_option": snapshot.jv_option,
                    "status": snapshot.status,
                    "entry_count": snapshot.entry_count,
                    "note": snapshot.note,
                },
                "entry_count": len(runners),
                "result_count": result_count,
                "is_resulted": result_count > 0,
                "runners": runners,
            }
        )
        if not race_ids and len(racecards) >= limit:
            break

    return {
        "db_path": db_path,
        "filter": {
            "start_date": start_date,
            "end_date": end_date,
            "race_ids": race_ids,
            "unresulted_only": unresulted_only,
            "limit": limit,
        },
        "race_count": len(racecards),
        "entry_count": sum(item["entry_count"] for item in racecards),
        "racecards": racecards,
    }


def count_results(db_path: str, race_id: str) -> int:
    with sqlite_connection(db_path) as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS count FROM results WHERE race_id = ?",
            [race_id],
        ).fetchone()
    return int(row["count"] or 0)


def print_text(payload: dict[str, Any]) -> None:
    print(f"db_path: {payload['db_path']}")
    print(f"race_count: {payload['race_count']}")
    print(f"entry_count: {payload['entry_count']}")
    print()

    for item in payload["racecards"]:
        race = item["race"]
        status = "resulted" if item["is_resulted"] else "unresulted"
        snapshot = item["snapshot"]
        source = item["source"]
        source_text = source
        if snapshot is not None:
            source_text += f" snapshot={snapshot['snapshot_id']} captured={snapshot['captured_at']}"
        print(
            f"{race['date']} {race['course_name']} {race['race_no']}R "
            f"{race['race_name']} {race['surface']} {race['distance']}m "
            f"post={race['post_time']} entries={item['entry_count']} results={item['result_count']} "
            f"{status} source={source_text}"
        )
        for runner in item["runners"]:
            body_weight = format_body_weight(runner["body_weight"], runner["body_weight_diff"])
            print(
                f"  {runner['horse_no']:>2} {runner['horse_name'] or runner['horse_id']} "
                f"frame={runner['frame_no']} jockey={runner['jockey_name']} "
                f"trainer={runner['trainer_name'] or '-'} weight={runner['carried_weight']} "
                f"body={body_weight} status={runner['status']}"
            )
        print()


def format_body_weight(body_weight: int | None, body_weight_diff: int | None) -> str:
    if body_weight is None:
        return "-"
    if body_weight_diff is None:
        return str(body_weight)
    sign = "+" if body_weight_diff > 0 else ""
    return f"{body_weight}({sign}{body_weight_diff})"


if __name__ == "__main__":
    main()
