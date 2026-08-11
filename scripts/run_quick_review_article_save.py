from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.articles.article_repository import ArticleRepository


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate and save one quick review article.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path",
    )
    parser.add_argument("--quick-validation-run-id", required=True)
    parser.add_argument("--article-version", default="quick_review_article_v0.1.0")
    parser.add_argument("--article-generation-run-id", default=None)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    repository = ArticleRepository(args.db_path)
    result = repository.save_quick_review_article(
        quick_validation_run_id=args.quick_validation_run_id,
        article_version=args.article_version,
        article_generation_run_id=args.article_generation_run_id,
    )
    print(
        json.dumps(
            {
                "article_generation_run_id": result.article_generation_run_id,
                "article_id": result.article_id,
                "section_count": result.section_count,
                "title": result.title,
                "summary": result.summary,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
