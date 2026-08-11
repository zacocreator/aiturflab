from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.articles.article_input_builder import ArticleInputBuilder
from src.articles.article_repository import ArticleRepository
from src.articles.ollama_writer import (
    OllamaArticleConfig,
    OllamaArticleWriter,
    build_ollama_article_prompt,
)
from src.articles.template_writer import TemplateArticleWriter


DEFAULT_DB_PATH = r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate an article with local Ollama and save it to SQLite.")
    parser.add_argument("--db-path", default=DEFAULT_DB_PATH)
    parser.add_argument("--config-path", default=r"E:\keiba-media-platform\config\wordpress.example.json")
    parser.add_argument("--prediction-run-id", required=True)
    parser.add_argument("--race-id", required=True)
    parser.add_argument("--agent-id", default="supervisor_agent_v0")
    parser.add_argument("--article-type", default="agent_prediction_ollama")
    parser.add_argument("--article-version", default="article_ollama_v0.1.0")
    parser.add_argument("--article-generation-run-id", default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--ollama-base-url", default=None)
    parser.add_argument("--temperature", type=float, default=None)
    parser.add_argument("--dry-run", action="store_true", help="Print prompt without calling Ollama or saving.")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    config = load_config(args.config_path)
    ollama_config = build_ollama_config(config, args)

    builder = ArticleInputBuilder(args.db_path)
    template_writer = TemplateArticleWriter(args.db_path)
    article_input = builder.build(args.prediction_run_id, args.race_id, args.agent_id)
    source_markdown = template_writer.render(article_input)
    prompt = build_ollama_article_prompt(article_input, source_markdown)

    if args.dry_run:
        print(
            json.dumps(
                {
                    "dry_run": True,
                    "ollama": {
                        "base_url": ollama_config.base_url,
                        "model": ollama_config.model,
                        "temperature": ollama_config.temperature,
                    },
                    "prompt": prompt,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    generated_markdown = OllamaArticleWriter(ollama_config).generate(article_input, source_markdown)
    result = ArticleRepository(args.db_path).save_generated_article_body(
        prediction_run_id=args.prediction_run_id,
        race_id=args.race_id,
        body_markdown=generated_markdown,
        article_type=args.article_type,
        article_version=args.article_version,
        agent_id=args.agent_id,
        run_mode="manual_ollama_save",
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


def load_config(path: str) -> dict[str, object]:
    config_path = Path(path)
    if not config_path.exists():
        return {}
    return json.loads(config_path.read_text(encoding="utf-8-sig"))


def build_ollama_config(config: dict[str, object], args: argparse.Namespace) -> OllamaArticleConfig:
    raw = config.get("Ollama")
    ollama = raw if isinstance(raw, dict) else {}
    return OllamaArticleConfig(
        base_url=args.ollama_base_url or str(ollama.get("BaseUrl") or "http://localhost:11434"),
        model=args.model or str(ollama.get("Model") or "llama3.1:8b"),
        temperature=args.temperature if args.temperature is not None else float(ollama.get("Temperature") or 0.3),
        timeout_seconds=int(ollama.get("TimeoutSeconds") or 120),
    )


if __name__ == "__main__":
    main()
