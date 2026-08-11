from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agents.prediction.supervisor_character_agent_v0 import (
    CharacterRun,
    SupervisorCharacterAgentV0,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run supervisor character agent v0 preview or save.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
    )
    parser.add_argument(
        "--character-run",
        action="append",
        required=True,
        help="Character run pair in agent_id=prediction_run_id format. Repeatable.",
    )
    parser.add_argument("--race-id", action="append", default=[], help="Target race_id. Repeatable.")
    parser.add_argument("--prediction-run-id", default=None)
    parser.add_argument("--save", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    character_runs = [parse_character_run(value) for value in args.character_run]
    agent = SupervisorCharacterAgentV0(args.db_path)
    race_ids = args.race_id or None
    if args.save:
        summary = agent.run_and_save(
            character_runs=character_runs,
            race_ids=race_ids,
            prediction_run_id=args.prediction_run_id,
        )
    else:
        summary = agent.run_preview(character_runs=character_runs, race_ids=race_ids)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def parse_character_run(value: str) -> CharacterRun:
    if "=" not in value:
        raise argparse.ArgumentTypeError("--character-run must be agent_id=prediction_run_id")
    agent_id, prediction_run_id = value.split("=", 1)
    agent_id = agent_id.strip()
    prediction_run_id = prediction_run_id.strip()
    if not agent_id or not prediction_run_id:
        raise argparse.ArgumentTypeError("--character-run must be agent_id=prediction_run_id")
    return CharacterRun(agent_id=agent_id, prediction_run_id=prediction_run_id)


if __name__ == "__main__":
    main()
