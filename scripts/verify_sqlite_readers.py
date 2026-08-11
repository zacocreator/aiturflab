from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.core.repositories import HorseRepository, PayoutRepository, RaceRepository, RunnerRepository


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Verify SQLite repositories against Raw/Core MVP database.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2024_race_difn.db",
        help="SQLite database path",
    )
    parser.add_argument(
        "--start-date",
        default="2024-01-01",
        help="Race period start date",
    )
    parser.add_argument(
        "--end-date",
        default="2024-12-31",
        help="Race period end date",
    )
    parser.add_argument(
        "--race-id",
        default=None,
        help="Optional race_id to inspect. If omitted, the first 2024 race with payouts is used.",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    db_path = Path(args.db_path)

    race_repository = RaceRepository(db_path)
    runner_repository = RunnerRepository(db_path)
    horse_repository = HorseRepository(db_path)
    payout_repository = PayoutRepository(db_path)

    races = race_repository.list_races(args.start_date, args.end_date, limit=5)
    print(f"[races] {args.start_date}..{args.end_date} count(sample)={len(races)}")
    for race in races:
        print(
            f"  {race.date} {race.race_id} {race.course_name}{race.race_no}R "
            f"{race.race_name} {race.distance}m field_size={race.field_size}"
        )

    selected_race_id = args.race_id
    if selected_race_id is None:
        for race in race_repository.list_races(args.start_date, args.end_date):
            payouts = payout_repository.list_payouts_by_race(race.race_id)
            if payouts:
                selected_race_id = race.race_id
                break

    if selected_race_id is None:
        raise RuntimeError("No race with payouts found in the specified period.")

    race = race_repository.get_race(selected_race_id)
    if race is None:
        raise RuntimeError(f"Race not found: {selected_race_id}")

    runners = runner_repository.list_runners_by_race(selected_race_id)
    payouts = payout_repository.list_payouts_by_race(selected_race_id)
    horse = horse_repository.get_horse(runners[0].horse_id) if runners else None
    pedigree = horse_repository.list_pedigree_ancestors(runners[0].horse_id)[:5] if runners else []

    print("\n[race]")
    print(
        f"  {race.date} {race.course_name}{race.race_no}R {race.race_name} "
        f"{race.distance}m {race.surface} weather={race.weather} track={race.track_condition}"
    )

    print("\n[runners]")
    for runner in runners[:5]:
        print(
            f"  #{runner.horse_no:02d} {runner.horse_name or runner.horse_id} "
            f"pos={runner.finish_position} time={runner.finish_time} "
            f"last3f={runner.last3f} odds={runner.win_odds} pop={runner.popularity}"
        )
    if len(runners) > 5:
        print(f"  ... total runners={len(runners)}")

    print("\n[payouts]")
    for payout in payouts[:10]:
        print(f"  {payout.bet_type} {payout.selection_key} -> {payout.payout}")

    if horse is not None:
        print("\n[horse]")
        print(
            f"  {horse.horse_id} {horse.horse_name} sire={horse.sire_name} "
            f"dam={horse.dam_name} damsire={horse.damsire_name}"
        )

    if pedigree:
        print("\n[pedigree sample]")
        for ancestor in pedigree:
            print(f"  {ancestor.ancestor_index}: {ancestor.ancestor_name} ({ancestor.ancestor_registration_number})")


if __name__ == "__main__":
    main()
