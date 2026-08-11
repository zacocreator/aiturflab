from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agents.prediction.racecard_specialist_preview import RacecardSpecialistPreview


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Preview specialist agents from racecard_entries without post-race results or odds."
    )
    parser.add_argument("--racecard-db-path", required=True)
    parser.add_argument("--feature-db-path", required=True)
    parser.add_argument("--race-id", required=True)
    parser.add_argument("--index-feature-version", default="feature_v0.1.0")
    parser.add_argument("--workout-feature-version", default="feature_v0.2.0")
    parser.add_argument("--condition-feature-version", default="feature_v0.3.0")
    parser.add_argument("--pedigree-feature-version", default="feature_v0.4.1")
    parser.add_argument("--pace-feature-version", default="feature_v0.5.2")
    parser.add_argument("--snapshot-status", default="active")
    args = parser.parse_args()

    preview = RacecardSpecialistPreview(
        racecard_db_path=args.racecard_db_path,
        feature_db_path=args.feature_db_path,
    )
    result = preview.run_preview(
        race_id=args.race_id,
        index_feature_version=args.index_feature_version,
        workout_feature_version=args.workout_feature_version,
        condition_feature_version=args.condition_feature_version,
        pedigree_feature_version=args.pedigree_feature_version,
        pace_feature_version=args.pace_feature_version,
        snapshot_status=args.snapshot_status,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
