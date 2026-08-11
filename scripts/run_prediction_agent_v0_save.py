from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agents.prediction import IndexAgentV0Preview


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run Prediction Agent v0 and save outputs.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path",
    )
    parser.add_argument("--start-date", default="2024-01-01")
    parser.add_argument("--end-date", default="2024-01-31")
    parser.add_argument("--feature-version", default="feature_v0.1.0")
    parser.add_argument("--prediction-run-id", default=None)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    agent = IndexAgentV0Preview(args.db_path)
    summary = agent.run_and_save(
        start_date=args.start_date,
        end_date=args.end_date,
        feature_version=args.feature_version,
        prediction_run_id=args.prediction_run_id,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
