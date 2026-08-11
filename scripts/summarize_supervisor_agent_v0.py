from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.compare_agent_validation import compare_agent_runs
from src.agents.prediction.supervisor_agent_v0 import AGENT_ID, AgentRun


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Summarize saved supervisor agent v0 run.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
    )
    parser.add_argument("--prediction-run-id", required=True)
    parser.add_argument("--start-date", default=None)
    parser.add_argument("--end-date", default=None)
    parser.add_argument("--jra-only", action="store_true")
    parser.add_argument("--json", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    conn = sqlite3.connect(args.db_path)
    conn.row_factory = sqlite3.Row
    try:
        summary = summarize_supervisor(
            conn,
            prediction_run_id=args.prediction_run_id,
            start_date=args.start_date,
            end_date=args.end_date,
            jra_only=args.jra_only,
        )
        if args.json:
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        else:
            print(render_summary(summary))
    finally:
        conn.close()


def summarize_supervisor(
    conn: sqlite3.Connection,
    *,
    prediction_run_id: str,
    start_date: str | None,
    end_date: str | None,
    jra_only: bool,
) -> dict[str, Any]:
    return compare_agent_runs(
        conn=conn,
        agent_runs=[AgentRun(agent_id=AGENT_ID, prediction_run_id=prediction_run_id)],
        start_date=start_date,
        end_date=end_date,
        jra_only=jra_only,
        top_n=3,
    )["agents"][0]


def render_summary(summary: dict[str, Any]) -> str:
    lines = [
        f"prediction_run_id: {summary['prediction_run_id']}",
        f"agent_id: {summary['agent_id']}",
        f"race_count: {summary['race_count']}",
        f"runner_count: {summary['runner_count']}",
        f"scored_count: {summary['scored_count']}",
        f"unknown_count: {summary['unknown_count']}",
        f"unknown_rate: {summary['unknown_rate']}",
        f"raw_score_distribution: {summary['raw_score_distribution']}",
        f"normalized_score_distribution: {summary['normalized_score_distribution']}",
        f"rank_1: {summary['rank_1']}",
        f"rank_top3: {summary['rank_top3']}",
        f"unknown_group: {summary['unknown_group']}",
        "confidence_distribution: "
        + ", ".join(f"{row['value']}:{row['count']}" for row in summary["confidence_distribution"]),
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    main()
