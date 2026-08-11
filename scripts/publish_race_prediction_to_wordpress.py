from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.cms.race_prediction_payload import (
    RacePredictionPayloadContext,
    build_race_prediction_rest_payload,
    resolve_linked_character_id,
    validate_aikl_payload,
)
from src.cms.wordpress_client import WordPressClient, WordPressConfig


DEFAULT_CONFIG_PATH = r"E:\keiba-media-platform\config\local.wordpress.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Publish structured article to WordPress race_prediction CPT.")
    parser.add_argument("--config-path", default=DEFAULT_CONFIG_PATH)
    parser.add_argument("--json-path", required=True)
    parser.add_argument("--markdown-path", required=True)
    parser.add_argument("--status", default=None, help="WordPress post status. Defaults to config DefaultStatus.")
    parser.add_argument(
        "--race-status",
        choices=["scheduled", "published", "finalized"],
        default="published",
        help="Business race status stored in _aikl_race_status.",
    )
    parser.add_argument("--linked-character-id", type=int, default=None)
    parser.add_argument("--post-type", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--update-existing", action="store_true")
    parser.add_argument(
        "--skip-schema-check",
        action="store_true",
        help="Skip REST schema check. Not recommended because unregistered meta may be silently ignored.",
    )
    parser.add_argument("--output-path", default=None, help="Optional path to write dry-run payload JSON.")
    return parser


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    args = build_parser().parse_args()
    config = load_config(args.config_path)
    wordpress_settings = get_wordpress_settings(config)
    wp_config = build_wordpress_config(wordpress_settings)
    post_type = args.post_type or str(wordpress_settings.get("PostType") or "race_prediction")

    article_payload = load_json(args.json_path)
    markdown = Path(args.markdown_path).read_text(encoding="utf-8-sig")
    character_ids = get_character_ids(wordpress_settings)
    linked_character_id = resolve_linked_character_id(
        article_payload=article_payload,
        character_ids=character_ids,
        explicit_character_id=args.linked_character_id,
    )

    rest_payload = build_race_prediction_rest_payload(
        article_payload=article_payload,
        markdown=markdown,
        context=RacePredictionPayloadContext(
            post_status=args.status or wp_config.default_status or "draft",
            race_status=args.race_status,
            linked_character_id=linked_character_id,
        ),
    )
    validation_errors = validate_aikl_payload(rest_payload)
    if validation_errors:
        raise SystemExit("Invalid race_prediction payload:\n- " + "\n- ".join(validation_errors))

    slug = str(rest_payload.get("slug") or "")
    if not slug:
        raise SystemExit("Payload slug is required.")

    if args.output_path:
        Path(args.output_path).write_text(json.dumps(rest_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.dry_run:
        existing_post = None
        if args.update_existing:
            existing_post = WordPressClient(wp_config).find_post_by_slug(post_type=post_type, slug=slug)
        print(
            json.dumps(
                {
                    "dry_run": True,
                    "wordpress_base_url": wp_config.base_url,
                    "post_type": post_type,
                    "slug": slug,
                    "linked_character_id": linked_character_id,
                    "update_existing": args.update_existing,
                    "existing_post_id": None if not existing_post else existing_post.get("id"),
                    "payload": rest_payload,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    client = WordPressClient(wp_config)
    if not args.skip_schema_check:
        schema_errors = check_race_prediction_schema(client=client, post_type=post_type)
        if schema_errors:
            raise SystemExit(
                "WordPress race_prediction REST schema is not compatible with the new payload:\n- "
                + "\n- ".join(schema_errors)
                + "\nFix WordPress CPT/meta REST registration before posting, or use --skip-schema-check only for debugging."
            )
    existing_post = client.find_post_by_slug(post_type=post_type, slug=slug) if args.update_existing else None
    if existing_post and existing_post.get("id") is not None:
        action = "updated"
        result = client.update_post(
            post_id=str(existing_post["id"]),
            title=str(rest_payload["title"]),
            content_markdown=markdown,
            status=str(rest_payload["status"]),
            slug=slug,
            excerpt=str(rest_payload.get("excerpt") or ""),
            post_type=post_type,
            meta=rest_payload.get("meta") if isinstance(rest_payload.get("meta"), dict) else None,
        )
    else:
        action = "created"
        result = client.create_post(
            title=str(rest_payload["title"]),
            content_markdown=markdown,
            status=str(rest_payload["status"]),
            slug=slug,
            excerpt=str(rest_payload.get("excerpt") or ""),
            post_type=post_type,
            meta=rest_payload.get("meta") if isinstance(rest_payload.get("meta"), dict) else None,
        )

    print(
        json.dumps(
            {
                "action": action,
                "post_type": post_type,
                "wordpress_post_id": result.post_id,
                "wordpress_url": result.url,
                "wordpress_status": result.status,
                "slug": result.response.get("slug"),
                "linked_character_id": linked_character_id,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def load_config(path: str) -> dict[str, Any]:
    config_path = Path(path)
    if not config_path.exists():
        raise SystemExit(f"WordPress config not found: {path}")
    return json.loads(config_path.read_text(encoding="utf-8-sig"))


def load_json(path: str) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def get_wordpress_settings(config: dict[str, Any]) -> dict[str, Any]:
    raw = config.get("WordPress")
    return raw if isinstance(raw, dict) else {}


def get_character_ids(wordpress_settings: dict[str, Any]) -> dict[str, Any]:
    raw = wordpress_settings.get("CharacterIds")
    return raw if isinstance(raw, dict) else {}


def build_wordpress_config(wordpress_settings: dict[str, Any]) -> WordPressConfig:
    base_url = str(wordpress_settings.get("BaseUrl") or "").strip()
    username = str(wordpress_settings.get("Username") or "").strip()
    password = str(wordpress_settings.get("ApplicationPassword") or "").strip()
    if not base_url or not username or not password:
        raise SystemExit("WordPress BaseUrl, Username, and ApplicationPassword are required.")
    return WordPressConfig(
        base_url=base_url,
        username=username,
        application_password=password,
        default_status=str(wordpress_settings.get("DefaultStatus") or "draft"),
        timeout_seconds=int(wordpress_settings.get("TimeoutSeconds") or 60),
        insecure_skip_tls_verify=bool(wordpress_settings.get("InsecureSkipTlsVerify", False)),
        rest_api_base_path=str(wordpress_settings.get("RestApiBasePath") or "/wp-json/wp/v2"),
    )


def check_race_prediction_schema(*, client: WordPressClient, post_type: str) -> list[str]:
    response = client._request_json(client._config.rest_api_base_path.rstrip("/") + "/" + post_type.strip("/"), method="OPTIONS")
    schema = response.get("schema") if isinstance(response, dict) else None
    properties = schema.get("properties") if isinstance(schema, dict) else None
    if not isinstance(properties, dict):
        return ["REST OPTIONS schema was not available."]
    errors: list[str] = []
    if "meta" not in properties:
        errors.append("REST schema does not expose a top-level 'meta' property.")
    return errors


if __name__ == "__main__":
    main()
