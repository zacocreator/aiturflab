from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.cms.wordpress_client import WordPressClient, WordPressConfig, build_wordpress_post_payload


DEFAULT_CONFIG_PATH = r"E:\keiba-media-platform\config\local.wordpress.json"
ARTICLE_VERSION = "structured_article_v0.1.0"
DEFAULT_POST_TYPE = "keiba_prediction"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Publish structured keiba prediction article to WordPress CPT.")
    parser.add_argument("--config-path", default=DEFAULT_CONFIG_PATH)
    parser.add_argument("--json-path", required=True)
    parser.add_argument("--markdown-path", required=True)
    parser.add_argument("--status", default=None)
    parser.add_argument("--slug", default=None)
    parser.add_argument("--post-type", default=DEFAULT_POST_TYPE)
    parser.add_argument(
        "--content-mode",
        choices=["summary", "full"],
        default="summary",
        help="Theme expects summary for the conclusion card. Use full only for debugging.",
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--update-existing",
        action="store_true",
        help="Update an existing post with the same slug instead of creating a duplicate.",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    config = load_config(args.config_path)
    wp_config = build_wordpress_config(config)
    payload_json = load_json(args.json_path)
    markdown = Path(args.markdown_path).read_text(encoding="utf-8-sig")

    title = build_title(payload_json)
    metadata = payload_json.get("metadata") if isinstance(payload_json.get("metadata"), dict) else {}
    agent_id = str(metadata.get("agent_id") or "").strip()
    slug = args.slug or build_slug(payload_json, agent_id)
    excerpt = build_excerpt(payload_json)
    meta = build_meta(payload_json)
    status = args.status or wp_config.default_status or "draft"
    content_markdown = markdown if args.content_mode == "full" else str(payload_json.get("summary") or "")

    request_payload = build_wordpress_post_payload(
        title=title,
        content_markdown=content_markdown,
        status=status,
        slug=slug,
        excerpt=excerpt,
        meta=meta,
    )

    if args.dry_run:
        existing_post = None
        if args.update_existing:
            existing_post = WordPressClient(wp_config).find_post_by_slug(post_type=args.post_type, slug=slug)
        print(
            json.dumps(
                {
                    "dry_run": True,
                    "wordpress_base_url": wp_config.base_url,
                    "post_type": args.post_type,
                    "title": title,
                    "slug": slug,
                    "update_existing": args.update_existing,
                    "existing_post_id": None if not existing_post else existing_post.get("id"),
                    "payload": request_payload,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    client = WordPressClient(wp_config)
    existing_post = client.find_post_by_slug(post_type=args.post_type, slug=slug) if args.update_existing else None
    if existing_post and existing_post.get("id") is not None:
        action = "updated"
        result = client.update_post(
            post_id=str(existing_post["id"]),
            title=title,
            content_markdown=content_markdown,
            status=status,
            slug=slug,
            excerpt=excerpt,
            post_type=args.post_type,
            meta=meta,
            categories=None,
            tags=None,
        )
    else:
        action = "created"
        result = client.create_post(
            title=title,
            content_markdown=content_markdown,
            status=status,
            slug=slug,
            excerpt=excerpt,
            post_type=args.post_type,
            meta=meta,
            categories=None,
            tags=None,
        )
    print(
        json.dumps(
            {
                "action": action,
                "post_type": args.post_type,
                "wordpress_post_id": result.post_id,
                "wordpress_url": result.url,
                "wordpress_status": result.status,
                "slug": result.response.get("slug"),
                "meta_race_id": _response_meta_value(result.response, "race_id"),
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


def build_wordpress_config(config: dict[str, Any]) -> WordPressConfig:
    raw = config.get("WordPress")
    wordpress = raw if isinstance(raw, dict) else {}
    base_url = str(wordpress.get("BaseUrl") or "").strip()
    username = str(wordpress.get("Username") or "").strip()
    password = str(wordpress.get("ApplicationPassword") or "").strip()
    if not base_url or not username or not password:
        raise SystemExit("WordPress BaseUrl, Username, and ApplicationPassword are required.")
    return WordPressConfig(
        base_url=base_url,
        username=username,
        application_password=password,
        default_status=str(wordpress.get("DefaultStatus") or "draft"),
        timeout_seconds=int(wordpress.get("TimeoutSeconds") or 60),
        insecure_skip_tls_verify=bool(wordpress.get("InsecureSkipTlsVerify", False)),
        rest_api_base_path=str(wordpress.get("RestApiBasePath") or "/wp-json/wp/v2"),
    )


def build_title(payload: dict[str, Any]) -> str:
    if payload.get("title"):
        return str(payload["title"])
    return f"{payload['race_date']} {payload['racecourse']}{payload['race_number']}R {payload['race_name']} 予想"


def build_slug(payload: dict[str, Any], agent_id: str) -> str:
    race_id = str(payload["race_id"])
    return race_id if not agent_id else f"{race_id}-{agent_id}"


def build_excerpt(payload: dict[str, Any]) -> str:
    return str(payload.get("race_highlight") or f"{payload['racecourse']}{payload['race_number']}R {payload['race_name']}の予想記事。")


def build_meta(payload: dict[str, Any]) -> dict[str, Any]:
    confidence = payload.get("confidence") or {}
    metadata = payload.get("metadata") or {}
    return {
        "race_id": str(payload.get("race_id") or ""),
        "race_date": str(payload.get("race_date") or ""),
        "racecourse": str(payload.get("racecourse") or ""),
        "race_number": int(payload.get("race_number") or 0),
        "race_name": str(payload.get("race_name") or ""),
        "start_time": str(payload.get("start_time") or ""),
        "surface": str(payload.get("surface") or ""),
        "distance": int(payload.get("distance") or 0),
        "track_condition": str(payload.get("track_condition") or ""),
        "field_size": int(payload.get("field_size") or 0),
        "prediction_run_id": str(metadata.get("prediction_run_id") or ""),
        "agent_id": str(metadata.get("agent_id") or ""),
        "article_type": str(metadata.get("article_type") or ""),
        "character_key": str(metadata.get("character_key") or ""),
        "character_name": str(metadata.get("character_name") or ""),
        "predictor_name": str(payload.get("predictor_name") or metadata.get("character_name") or ""),
        "grade_badge": str(payload.get("grade_badge") or ""),
        "race_meta": str(payload.get("race_meta") or ""),
        "race_date_iso": str(payload.get("race_date_iso") or payload.get("race_date") or ""),
        "confidence_level": str(payload.get("confidence_level") or _confidence_level(confidence.get("score") or 0)),
        "confidence_percent": int(payload.get("confidence_percent") or confidence.get("score") or 0),
        "entries_data": json.dumps(payload.get("entries_data") or [], ensure_ascii=False),
        "featured_image_prompt": str(payload.get("featured_image_prompt") or ""),
        "_grade_badge": str(payload.get("grade_badge") or ""),
        "_race_meta": str(payload.get("race_meta") or ""),
        "_race_date_iso": str(payload.get("race_date_iso") or payload.get("race_date") or ""),
        "_race_date": str(payload.get("race_date") or ""),
        "_confidence_level": str(payload.get("confidence_level") or _confidence_level(confidence.get("score") or 0)),
        "_confidence_percent": int(payload.get("confidence_percent") or confidence.get("score") or 0),
        "_entries_data": json.dumps(payload.get("entries_data") or [], ensure_ascii=False),
        "article_version": ARTICLE_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "confidence_score": int(confidence.get("score") or 0),
        "confidence_grade": str(confidence.get("grade") or ""),
        "confidence_reason": str(confidence.get("reason") or ""),
        "marks_json": json.dumps(with_mark_labels(payload.get("marks") or []), ensure_ascii=False),
        "bets_json": json.dumps(payload.get("bets") or [], ensure_ascii=False),
        "structured_payload_json": json.dumps(payload, ensure_ascii=False),
    }


def _confidence_level(score: int | float) -> str:
    value = float(score)
    if value >= 80:
        return "高"
    if value >= 40:
        return "中"
    return "低"


def with_mark_labels(marks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    labels = {
        "◎": "本命",
        "○": "対抗",
        "▲": "単穴",
        "△": "連下",
        "☆": "注意",
    }
    result = []
    for mark in marks:
        item = dict(mark)
        if not item.get("label"):
            item["label"] = labels.get(str(item.get("mark") or ""), "")
        result.append(item)
    return result


def _response_meta_value(response: dict[str, Any], key: str) -> Any:
    meta = response.get("meta")
    if isinstance(meta, dict):
        return meta.get(key)
    return None


if __name__ == "__main__":
    main()
