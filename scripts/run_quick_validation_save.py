from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.validation.quick_result_validator import QuickResultValidator


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Save quick validation from saved predictions and quick_result_*.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path",
    )
    parser.add_argument("--prediction-run-id", required=True)
    parser.add_argument("--race-id", required=True)
    parser.add_argument("--agent-id", default="index_agent_v0")
    parser.add_argument("--quick-result-snapshot-id", default=None)
    parser.add_argument("--validation-version", default="quick_validation_v0.1.0")
    parser.add_argument("--quick-validation-run-id", default=None)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    validator = QuickResultValidator(args.db_path)
    result = validator.save_quick_validation(
        prediction_run_id=args.prediction_run_id,
        race_id=args.race_id,
        agent_id=args.agent_id,
        quick_result_snapshot_id=args.quick_result_snapshot_id,
        validation_version=args.validation_version,
        quick_validation_run_id=args.quick_validation_run_id,
    )
    print(
        json.dumps(
            {
                "quick_validation_run_id": result.quick_validation_run_id,
                "prediction_run_id": result.prediction_run_id,
                "quick_result_snapshot_id": result.quick_result_snapshot_id,
                "race_id": result.race_id,
                "top_pick_finish_position": result.top_pick_finish_position,
                "top_pick_win": result.top_pick_win,
                "top_pick_place": result.top_pick_place,
                "marked_horses_in_top3": result.marked_horses_in_top3,
                "winner_mark": result.winner_mark,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
