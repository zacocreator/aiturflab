from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.publish_structured_article_to_wordpress import load_config
from src.agents.prediction.llm_character_agent_v0 import LlmCharacterAgentV0, OllamaSettings, character_settings_from_key


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run LLM character agent v0 preview or save.")
    parser.add_argument("--config-path", default=r"E:\keiba-media-platform\config\local.wordpress.json")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
    )
    parser.add_argument("--source-prediction-run-id", required=True)
    parser.add_argument("--race-id", required=True)
    parser.add_argument("--prediction-run-id", default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--ollama-base-url", default=None)
    parser.add_argument("--temperature", type=float, default=None)
    parser.add_argument(
        "--character",
        default="index",
        help="LLM character key. MVP supports: index",
    )
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--output-json", default=None)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    config = load_config(args.config_path)
    ollama_config = config.get("Ollama") if isinstance(config.get("Ollama"), dict) else {}
    ollama = OllamaSettings(
        base_url=args.ollama_base_url or str(ollama_config.get("BaseUrl") or "http://localhost:11434"),
        model=args.model or str(ollama_config.get("Model") or "gemma4:31b-cloud"),
        temperature=args.temperature if args.temperature is not None else float(ollama_config.get("Temperature") or 0.1),
        timeout_seconds=int(ollama_config.get("TimeoutSeconds") or 240),
    )
    agent = LlmCharacterAgentV0(args.db_path)
    character = character_settings_from_key(args.character)
    if args.save:
        result = agent.run_and_save(
            source_prediction_run_id=args.source_prediction_run_id,
            race_id=args.race_id,
            ollama=ollama,
            prediction_run_id=args.prediction_run_id,
            character=character,
        )
    else:
        result = agent.run_preview(
            source_prediction_run_id=args.source_prediction_run_id,
            race_id=args.race_id,
            ollama=ollama,
            character=character,
        )
    if args.output_json:
        Path(args.output_json).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(trim_for_stdout(result), ensure_ascii=False, indent=2))


def trim_for_stdout(result: dict[str, object]) -> dict[str, object]:
    return {
        "agent_id": result.get("agent_id"),
        "saved": result.get("saved"),
        "prediction_run_id": result.get("prediction_run_id"),
        "source_prediction_run_id": result.get("source_prediction_run_id"),
        "race_id": result.get("race_id"),
        "ollama_model": result.get("ollama_model"),
        "validation_warnings": result.get("validation_warnings"),
        "summary": result.get("summary"),
        "saved_counts": result.get("saved_counts"),
    }


if __name__ == "__main__":
    main()
