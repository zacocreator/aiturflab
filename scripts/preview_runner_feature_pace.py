from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.features.pace import FEATURE_VERSION
from src.features.pace.repository import PaceRepository


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Preview saved runner_feature_pace rows by race.")
    parser.add_argument("--db-path", default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db")
    parser.add_argument("--race-id", required=True)
    parser.add_argument("--feature-version", default=FEATURE_VERSION)
    parser.add_argument("--json", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    repository = PaceRepository(args.db_path)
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
            f"preferred={row.preferred_pace_type or '-'} expected={row.expected_pace_type or '-'} "
            f"match={row.pace_match_score} style={row.running_style_proxy or '-'} "
            f"style_adv={row.style_advantage_score} conf={row.pace_feature_confidence}"
        )


if __name__ == "__main__":
    main()
