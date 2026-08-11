from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.features.workout import FEATURE_VERSION
from src.features.workout.repository import WorkoutRepository


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Preview saved runner_feature_workout rows by race.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_phase2_workout_feature_test.db",
        help="SQLite database path",
    )
    parser.add_argument("--race-id", required=True)
    parser.add_argument("--feature-version", default=FEATURE_VERSION)
    parser.add_argument("--json", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    repository = WorkoutRepository(args.db_path)
    rows = repository.list_saved_features_by_race(args.race_id, args.feature_version)
    payload = {
        "db_path": args.db_path,
        "race_id": args.race_id,
        "feature_version": args.feature_version,
        "row_count": len(rows),
        "rows": [row.__dict__ for row in rows],
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    print(f"race_id: {args.race_id}")
    print(f"feature_version: {args.feature_version}")
    print(f"row_count: {len(rows)}")
    print("")
    for row in rows:
        print(
            f"{row.horse_no or '-':>2} {row.horse_name or row.horse_id} "
            f"course={row.latest_course_type} dist={row.latest_distance}F time={row.latest_time} "
            f"last3f={row.latest_last_3f} last1f={row.latest_last_1f} "
            f"count30={row.workout_count_30d} conf={row.workout_feature_confidence}"
        )
        if row.workout_comment:
            print(f"   {row.workout_comment}")


if __name__ == "__main__":
    main()
