from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.features.condition import FEATURE_VERSION
from src.features.condition.repository import ConditionRepository


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Preview saved runner_feature_condition rows by race.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path",
    )
    parser.add_argument("--race-id", required=True)
    parser.add_argument("--feature-version", default=FEATURE_VERSION)
    parser.add_argument("--json", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    repository = ConditionRepository(args.db_path)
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
            f"dist={row.distance_fit_score} course={row.course_fit_score} surface={row.surface_fit_score} "
            f"going={row.going_fit_score} rotation={row.rotation_fit_score} "
            f"same={row.same_condition_runs} similar={row.similar_condition_runs} conf={row.condition_feature_confidence}"
        )


if __name__ == "__main__":
    main()
