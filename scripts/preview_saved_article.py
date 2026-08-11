from __future__ import annotations

import argparse
import json
import sqlite3


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Preview one saved article from SQLite.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path",
    )
    parser.add_argument("--article-generation-run-id", default=None)
    parser.add_argument("--article-id", default=None)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if not args.article_generation_run_id and not args.article_id:
        raise SystemExit("Either --article-generation-run-id or --article-id is required.")

    conn = sqlite3.connect(args.db_path)
    conn.row_factory = sqlite3.Row
    try:
        article = load_article(conn, args.article_generation_run_id, args.article_id)
        sections = load_sections(conn, article["article_id"])
        print(
            json.dumps(
                {
                    "article": dict(article),
                    "sections": [dict(section) for section in sections],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    finally:
        conn.close()


def load_article(
    conn: sqlite3.Connection,
    article_generation_run_id: str | None,
    article_id: str | None,
) -> sqlite3.Row:
    if article_id:
        row = conn.execute(
            """
            SELECT
              article_id,
              article_generation_run_id,
              race_id,
              prediction_run_id,
              article_type,
              title,
              summary,
              body_markdown,
              status,
              article_version,
              source_prediction_version,
              source_feature_version,
              generated_at,
              created_at,
              updated_at
            FROM articles
            WHERE article_id = ?
            """,
            [article_id],
        ).fetchone()
    else:
        row = conn.execute(
            """
            SELECT
              article_id,
              article_generation_run_id,
              race_id,
              prediction_run_id,
              article_type,
              title,
              summary,
              body_markdown,
              status,
              article_version,
              source_prediction_version,
              source_feature_version,
              generated_at,
              created_at,
              updated_at
            FROM articles
            WHERE article_generation_run_id = ?
            ORDER BY created_at DESC
            LIMIT 1
            """,
            [article_generation_run_id],
        ).fetchone()
    if row is None:
        raise SystemExit("Saved article not found.")
    return row


def load_sections(conn: sqlite3.Connection, article_id: str) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT
          article_section_id,
          article_id,
          section_order,
          section_type,
          heading,
          content_markdown,
          source_agent_id,
          source_horse_id,
          created_at,
          updated_at
        FROM article_sections
        WHERE article_id = ?
        ORDER BY section_order
        """,
        [article_id],
    ).fetchall()


if __name__ == "__main__":
    main()

