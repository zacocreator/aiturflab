from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.articles.structured_article_builder import StructuredArticleBuildOptions, StructuredArticleBuilder
from src.articles.structured_markdown_writer import render_structured_article_markdown


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build structured article JSON and Markdown preview.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
    )
    parser.add_argument("--prediction-run-id", required=True)
    parser.add_argument("--race-id", action="append", required=True)
    parser.add_argument("--agent-id", default="index_character_agent_v0")
    parser.add_argument("--output-dir", default=r"E:\keiba-media-platform\docs\preview\structured_articles")
    parser.add_argument("--max-budget-yen", type=int, default=10000)
    parser.add_argument(
        "--include-agent-id-in-filename",
        action="store_true",
        help="Use race_id + agent_id in output filenames so multiple character articles can coexist.",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    builder = StructuredArticleBuilder(
        args.db_path,
        options=StructuredArticleBuildOptions(max_budget_yen=args.max_budget_yen),
    )
    results = []
    for race_id in args.race_id:
        payload = builder.build(
            prediction_run_id=args.prediction_run_id,
            race_id=race_id,
            agent_id=args.agent_id,
        )
        filename_stem = (
            f"{race_id}_{args.agent_id}_structured_article"
            if args.include_agent_id_in_filename
            else f"{race_id}_structured_article"
        )
        json_path = output_dir / f"{filename_stem}.json"
        md_path = output_dir / f"{filename_stem}.md"
        json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        md_path.write_text(render_structured_article_markdown(payload), encoding="utf-8")
        results.append(
            {
                "race_id": race_id,
                "json_path": str(json_path),
                "markdown_path": str(md_path),
                "total_bet_amount": payload["total_bet_amount"],
                "confidence": payload["confidence"],
                "is_pass": payload["is_pass"],
            }
        )

    print(json.dumps({"generated": results}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
