from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.features.pedigree import FEATURE_VERSION
from src.features.pedigree.repository import PedigreeRepository


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Preview saved runner_feature_pedigree rows by race.")
    parser.add_argument("--db-path", default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db")
    parser.add_argument("--race-id", required=True)
    parser.add_argument("--feature-version", default=FEATURE_VERSION)
    parser.add_argument("--json", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    repository = PedigreeRepository(args.db_path)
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
            f"sire={row.sire_name or '-'} bms={row.broodmare_sire_name or '-'} "
            f"pedigree={row.pedigree_condition_score} conf={row.pedigree_feature_confidence} "
            f"sire_samples={row.sire_sample_count} bms_samples={row.bms_sample_count} similar={row.similar_pedigree_runs}"
        )


if __name__ == "__main__":
    main()
