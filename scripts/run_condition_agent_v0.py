from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agents.prediction.condition_agent_v0 import ConditionAgentV0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run condition agent v0 preview or save.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path",
    )
    parser.add_argument("--feature-version", default="feature_v0.3.0")
    parser.add_argument("--start-date", default=None)
    parser.add_argument("--end-date", default=None)
    parser.add_argument("--race-id", action="append", default=[], help="Target race id. Repeatable.")
    parser.add_argument("--prediction-run-id", default=None)
    parser.add_argument("--save", action="store_true", help="Save scores to agent_scores.")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    agent = ConditionAgentV0(args.db_path)
    if args.save:
        summary = agent.run_and_save(
            feature_version=args.feature_version,
            start_date=args.start_date,
            end_date=args.end_date,
            race_ids=args.race_id,
            prediction_run_id=args.prediction_run_id,
        )
    else:
        summary = agent.run_preview(
            feature_version=args.feature_version,
            start_date=args.start_date,
            end_date=args.end_date,
            race_ids=args.race_id,
        )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
