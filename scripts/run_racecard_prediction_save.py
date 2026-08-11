from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agents.prediction.racecard_prediction_saver import RacecardPredictionSaver


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Save formal racecard-based specialist predictions.")
    parser.add_argument("--racecard-db-path", required=True, help="SQLite DB containing racecard_* tables.")
    parser.add_argument("--feature-db-path", required=True, help="SQLite DB containing features and prediction tables.")
    parser.add_argument("--start-date", default=None)
    parser.add_argument("--end-date", default=None)
    parser.add_argument("--race-id", action="append", default=[], help="Target race_id. Repeatable.")
    parser.add_argument("--prediction-run-id", default=None)
    parser.add_argument("--snapshot-status", default="active")
    parser.add_argument("--index-feature-version", default="feature_v0.1.0")
    parser.add_argument("--workout-feature-version", default="feature_v0.2.0")
    parser.add_argument("--condition-feature-version", default="feature_v0.3.0")
    parser.add_argument("--pedigree-feature-version", default="feature_v0.4.1")
    parser.add_argument("--pace-feature-version", default="feature_v0.5.2")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    saver = RacecardPredictionSaver(args.racecard_db_path, args.feature_db_path)
    race_ids = saver.list_race_ids(
        start_date=args.start_date,
        end_date=args.end_date,
        race_ids=args.race_id,
        snapshot_status=args.snapshot_status,
    )
    summary = saver.run_and_save(
        race_ids=race_ids,
        prediction_run_id=args.prediction_run_id,
        snapshot_status=args.snapshot_status,
        index_feature_version=args.index_feature_version,
        workout_feature_version=args.workout_feature_version,
        condition_feature_version=args.condition_feature_version,
        pedigree_feature_version=args.pedigree_feature_version,
        pace_feature_version=args.pace_feature_version,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
