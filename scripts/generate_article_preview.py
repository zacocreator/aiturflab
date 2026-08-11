from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.articles.template_writer import TemplateArticleWriter


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate template-based article preview from saved prediction data.")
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
    writer = TemplateArticleWriter(args.db_path)
    article = writer.write_article(
        prediction_run_id=args.prediction_run_id,
        race_id=args.race_id,
        agent_id=args.agent_id,
    )
    print(article)


if __name__ == "__main__":
    main()
