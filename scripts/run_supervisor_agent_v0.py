from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agents.prediction.supervisor_agent_v0 import (
    DEFAULT_FEATURE_VERSION,
    AgentRun,
    SupervisorAgentV0,
)
from scripts.compare_agent_validation import DEFAULT_AGENTS, find_latest_prediction_run_id


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run supervisor agent v0 preview or save.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
    )
    parser.add_argument("--start-date", default=None)
    parser.add_argument("--end-date", default=None)
    parser.add_argument("--race-id", action="append", default=[])
    parser.add_argument(
        "--agent-run",
        action="append",
        default=[],
        help="Explicit agent run in AGENT_ID=PREDICTION_RUN_ID format. Can be repeated.",
    )
    parser.add_argument("--min-race-count", type=int, default=100)
    parser.add_argument("--feature-version", default=DEFAULT_FEATURE_VERSION)
    parser.add_argument("--prediction-run-id", default=None)
    parser.add_argument("--jra-only", action="store_true")
    parser.add_argument("--save", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    agent_runs = resolve_agent_runs(args.db_path, args.agent_run, args.min_race_count)
    agent = SupervisorAgentV0(args.db_path)
    if args.save:
        summary = agent.run_and_save(
            agent_runs=agent_runs,
            start_date=args.start_date,
            end_date=args.end_date,
            race_ids=args.race_id,
            jra_only=args.jra_only,
            prediction_run_id=args.prediction_run_id,
            feature_version=args.feature_version,
        )
    else:
        summary = agent.run_preview(
            agent_runs=agent_runs,
            start_date=args.start_date,
            end_date=args.end_date,
            race_ids=args.race_id,
            jra_only=args.jra_only,
        )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def resolve_agent_runs(db_path: str, explicit_agent_runs: list[str], min_race_count: int) -> list[AgentRun]:
    runs: dict[str, str] = {}
    for value in explicit_agent_runs:
        if "=" not in value:
            raise SystemExit("--agent-run must use AGENT_ID=PREDICTION_RUN_ID format.")
        agent_id, prediction_run_id = value.split("=", 1)
        runs[agent_id.strip()] = prediction_run_id.strip()

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        for agent_id in DEFAULT_AGENTS:
            if agent_id in runs:
                continue
            latest = find_latest_prediction_run_id(conn, agent_id, min_race_count=min_race_count)
            if latest is not None:
                runs[agent_id] = latest
    finally:
        conn.close()

    if not runs:
        raise SystemExit("No input agent runs found.")
    return [AgentRun(agent_id=agent_id, prediction_run_id=prediction_run_id) for agent_id, prediction_run_id in sorted(runs.items())]


if __name__ == "__main__":
    main()
