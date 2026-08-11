from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.articles.article_input_builder import ArticleInputBuilder


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build article input JSON from saved prediction data.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path",
    )
    parser.add_argument(
        "--prediction-run-id",
        required=True,
        help="Saved prediction_run_id",
    )
    parser.add_argument(
        "--race-id",
        required=True,
        help="Target race_id",
    )
    parser.add_argument(
        "--agent-id",
        default="index_agent_v0",
        help="Agent id",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    builder = ArticleInputBuilder(args.db_path)
    article_input = builder.build(
        prediction_run_id=args.prediction_run_id,
        race_id=args.race_id,
        agent_id=args.agent_id,
    )
    print(json.dumps(article_input.to_dict(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
