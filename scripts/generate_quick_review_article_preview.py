from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.articles.quick_review_template_writer import QuickReviewTemplateWriter


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate quick review article preview from quick_validation_*.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path",
    )
    parser.add_argument("--quick-validation-run-id", required=True)
    parser.add_argument("--show-input-json", action="store_true")
    parser.add_argument("--output-md", default=None, help="Optional path to write Markdown output.")
    parser.add_argument("--output-json", default=None, help="Optional path to write article input JSON.")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    writer = QuickReviewTemplateWriter(args.db_path)
    article_input = writer.build_article_input(args.quick_validation_run_id)
    article_markdown = writer.render(article_input)

    if args.output_md:
        Path(args.output_md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output_md).write_text(article_markdown, encoding="utf-8")

    if args.output_json:
        Path(args.output_json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output_json).write_text(
            json.dumps(article_input, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    if args.show_input_json:
        print(json.dumps(article_input, ensure_ascii=False, indent=2))
        return

    print(article_markdown)


if __name__ == "__main__":
    main()
