from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.articles.schema import ensure_article_schema
from src.cms.wordpress_client import (
    WordPressClient,
    WordPressConfig,
    build_wordpress_post_payload,
)


DEFAULT_DB_PATH = r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db"
DEFAULT_CONFIG_PATH = r"E:\keiba-media-platform\config\local.wordpress.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Publish a saved article to WordPress as a draft.")
    parser.add_argument("--db-path", default=DEFAULT_DB_PATH)
    parser.add_argument("--config-path", default=DEFAULT_CONFIG_PATH)
    parser.add_argument("--article-id", default=None)
    parser.add_argument("--article-generation-run-id", default=None)
    parser.add_argument("--status", default=None, help="WordPress post status. MVP default is draft.")
    parser.add_argument("--slug", default=None)
    parser.add_argument("--dry-run", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if not args.article_id and not args.article_generation_run_id:
        raise SystemExit("Either --article-id or --article-generation-run-id is required.")

    config = load_config(args.config_path)
    wp_config = build_wordpress_config(config)
    article = load_article(args.db_path, args.article_id, args.article_generation_run_id)
    slug = args.slug or build_default_slug(article)
    payload = build_wordpress_post_payload(
        title=article["title"],
        content_markdown=article["body_markdown"],
        status=args.status or wp_config.default_status,
        slug=slug,
        excerpt=article["summary"],
        categories=wp_config.default_categories,
        tags=wp_config.default_tags,
    )

    if args.dry_run:
        print(
            json.dumps(
                {
                    "dry_run": True,
                    "article_id": article["article_id"],
                    "article_generation_run_id": article["article_generation_run_id"],
                    "wordpress_base_url": wp_config.base_url,
                    "payload": payload,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    result = WordPressClient(wp_config).create_post(
        title=article["title"],
        content_markdown=article["body_markdown"],
        status=args.status,
        slug=slug,
        excerpt=article["summary"],
    )
    cms_post_id = save_cms_post_result(
        db_path=args.db_path,
        article=article,
        payload=payload,
        result=result.response,
        cms_post_id=result.post_id,
        cms_url=result.url,
        cms_status=result.status,
        error_message=None,
    )
    print(
        json.dumps(
            {
                "article_cms_post_id": cms_post_id,
                "article_id": article["article_id"],
                "wordpress_post_id": result.post_id,
                "wordpress_url": result.url,
                "wordpress_status": result.status,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def load_config(path: str) -> dict[str, object]:
    config_path = Path(path)
    if not config_path.exists():
        raise SystemExit(f"WordPress config not found: {path}")
    return json.loads(config_path.read_text(encoding="utf-8-sig"))


def build_wordpress_config(config: dict[str, object]) -> WordPressConfig:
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
        default_categories=_int_list(wordpress.get("DefaultCategories")),
        default_tags=_int_list(wordpress.get("DefaultTags")),
        timeout_seconds=int(wordpress.get("TimeoutSeconds") or 60),
        insecure_skip_tls_verify=bool(wordpress.get("InsecureSkipTlsVerify", False)),
        rest_api_base_path=str(wordpress.get("RestApiBasePath") or "/wp-json/wp/v2"),
    )


def load_article(db_path: str, article_id: str | None, article_generation_run_id: str | None) -> sqlite3.Row:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        ensure_article_schema(conn)
        if article_id:
            row = conn.execute("SELECT * FROM articles WHERE article_id = ?", [article_id]).fetchone()
        else:
            row = conn.execute(
                """
                SELECT *
                FROM articles
                WHERE article_generation_run_id = ?
                ORDER BY created_at DESC
                LIMIT 1
                """,
                [article_generation_run_id],
            ).fetchone()
        if row is None:
            raise SystemExit("Article not found.")
        return row
    finally:
        conn.close()


def save_cms_post_result(
    *,
    db_path: str,
    article: sqlite3.Row,
    payload: dict[str, object],
    result: dict[str, object],
    cms_post_id: str | None,
    cms_url: str | None,
    cms_status: str,
    error_message: str | None,
) -> str:
    now = datetime.now(timezone.utc).isoformat()
    article_cms_post_id = f"wordpress_{article['article_id']}_{uuid4().hex[:8]}"
    conn = sqlite3.connect(db_path)
    try:
        ensure_article_schema(conn)
        conn.execute(
            """
            INSERT INTO article_cms_posts (
              article_cms_post_id, article_id, article_generation_run_id, cms_provider,
              cms_post_id, cms_url, cms_status, request_payload_json, response_json,
              error_message, published_at, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                article_cms_post_id,
                article["article_id"],
                article["article_generation_run_id"],
                "wordpress",
                cms_post_id,
                cms_url,
                cms_status,
                json.dumps(payload, ensure_ascii=False),
                json.dumps(result, ensure_ascii=False),
                error_message,
                now if cms_status in {"publish", "future", "private", "draft"} else None,
                now,
                now,
            ],
        )
        conn.commit()
        return article_cms_post_id
    finally:
        conn.close()


def build_default_slug(article: sqlite3.Row) -> str:
    return f"race-{article['race_id']}-{article['article_type']}"


def _int_list(value: object) -> list[int] | None:
    if not isinstance(value, list):
        return None
    result: list[int] = []
    for item in value:
        try:
            result.append(int(item))
        except (TypeError, ValueError):
            continue
    return result or None


if __name__ == "__main__":
    main()
