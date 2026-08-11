from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agents.prediction.character_agent_v0 import (
    CHARACTER_CONFIGS,
    CharacterAgentV0,
    get_character_config,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run character prediction agent v0 preview or save.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
    )
    parser.add_argument("--agent-id", required=True, choices=sorted(CHARACTER_CONFIGS))
    parser.add_argument("--source-prediction-run-id", required=True)
    parser.add_argument("--race-id", action="append", default=[], help="Target race_id. Repeatable.")
    parser.add_argument("--prediction-run-id", default=None)
    parser.add_argument("--save", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    agent = CharacterAgentV0(args.db_path, get_character_config(args.agent_id))
    race_ids = args.race_id or None
    if args.save:
        summary = agent.run_and_save(
            source_prediction_run_id=args.source_prediction_run_id,
            race_ids=race_ids,
            prediction_run_id=args.prediction_run_id,
        )
    else:
        summary = agent.run_preview(
            source_prediction_run_id=args.source_prediction_run_id,
            race_ids=race_ids,
        )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
