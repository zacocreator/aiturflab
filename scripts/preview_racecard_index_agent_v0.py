from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agents.prediction.racecard_index_agent_v0 import RacecardIndexAgentV0Preview


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Preview index_agent_v0 from saved racecard_entries without post-race odds/results."
    )
    parser.add_argument("--racecard-db-path", required=True, help="SQLite DB that contains racecard_* tables.")
    parser.add_argument(
        "--feature-db-path",
        default=None,
        help="SQLite DB that contains result_time_index_scores. Defaults to --racecard-db-path.",
    )
    parser.add_argument("--race-id", required=True)
    parser.add_argument("--feature-version", default="feature_v0.1.0")
    parser.add_argument("--snapshot-status", default="active")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    preview = RacecardIndexAgentV0Preview(
        racecard_db_path=args.racecard_db_path,
        feature_db_path=args.feature_db_path,
    )
    summary = preview.run_preview(
        race_id=args.race_id,
        feature_version=args.feature_version,
        snapshot_status=args.snapshot_status,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
