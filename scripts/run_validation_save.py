from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.validation.prediction_validator import PredictionValidator


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate saved predictions and persist race/horse results.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path",
    )
    parser.add_argument("--prediction-run-id", required=True)
    parser.add_argument("--validation-version", default="validation_v0.1.0")
    parser.add_argument("--agent-id", default="index_agent_v0")
    parser.add_argument("--validation-run-id", default=None)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    validator = PredictionValidator(args.db_path)
    result = validator.save_validation(
        prediction_run_id=args.prediction_run_id,
        agent_id=args.agent_id,
        validation_version=args.validation_version,
        validation_run_id=args.validation_run_id,
    )
    print(
        json.dumps(
            {
                "validation_run_id": result.validation_run_id,
                "race_count": result.race_count,
                "horse_count": result.horse_count,
                "mark_counts": result.mark_counts,
                "strength_rank_1": result.strength_rank_1,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
