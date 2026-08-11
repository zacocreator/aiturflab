from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agents.prediction.bet_suggestion_v0 import BetSuggestionGeneratorV0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Preview or save MVP bet suggestions from saved predictions.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
    )
    parser.add_argument("--prediction-run-id", required=True)
    parser.add_argument("--race-id", required=True)
    parser.add_argument("--agent-id", default="index_character_agent_v0")
    parser.add_argument("--save", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    generator = BetSuggestionGeneratorV0(args.db_path)
    if args.save:
        result = generator.save(
            prediction_run_id=args.prediction_run_id,
            race_id=args.race_id,
            agent_id=args.agent_id,
        )
    else:
        result = generator.preview(
            prediction_run_id=args.prediction_run_id,
            race_id=args.race_id,
            agent_id=args.agent_id,
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
