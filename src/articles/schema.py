from __future__ import annotations

from typing import Any


ARTICLE_GENERATION_RUNS_DDL = """
CREATE TABLE IF NOT EXISTS article_generation_runs (
  article_generation_run_id TEXT PRIMARY KEY,
  race_id TEXT NOT NULL,
  prediction_run_id TEXT NOT NULL,
  article_type TEXT NOT NULL,
  article_version TEXT NOT NULL,
  source_prediction_version TEXT NULL,
  source_feature_version TEXT NULL,
  run_mode TEXT NULL,
  status TEXT NOT NULL,
  started_at TEXT NULL,
  finished_at TEXT NULL,
  error_message TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
"""


ARTICLES_DDL = """
CREATE TABLE IF NOT EXISTS articles (
  article_id TEXT PRIMARY KEY,
  article_generation_run_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  prediction_run_id TEXT NOT NULL,
  article_type TEXT NOT NULL,
  title TEXT NOT NULL,
  summary TEXT NULL,
  body_markdown TEXT NOT NULL,
  status TEXT NOT NULL,
  article_version TEXT NOT NULL,
  source_prediction_version TEXT NULL,
  source_feature_version TEXT NULL,
  generated_at TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
"""


ARTICLE_SECTIONS_DDL = """
CREATE TABLE IF NOT EXISTS article_sections (
  article_section_id TEXT PRIMARY KEY,
  article_id TEXT NOT NULL,
  section_order INTEGER NOT NULL,
  section_type TEXT NOT NULL,
  heading TEXT NULL,
  content_markdown TEXT NOT NULL,
  source_agent_id TEXT NULL,
  source_horse_id TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
"""


ARTICLE_INDEXES_DDL = [
    "CREATE INDEX IF NOT EXISTS idx_article_generation_runs_race ON article_generation_runs (race_id);",
    "CREATE INDEX IF NOT EXISTS idx_article_generation_runs_prediction_run ON article_generation_runs (prediction_run_id);",
    "CREATE INDEX IF NOT EXISTS idx_article_generation_runs_status ON article_generation_runs (status);",
    "CREATE INDEX IF NOT EXISTS idx_articles_race ON articles (race_id);",
    "CREATE INDEX IF NOT EXISTS idx_articles_prediction_run ON articles (prediction_run_id);",
    "CREATE INDEX IF NOT EXISTS idx_articles_status ON articles (status);",
    "CREATE INDEX IF NOT EXISTS idx_articles_generation_run ON articles (article_generation_run_id);",
    "CREATE INDEX IF NOT EXISTS idx_article_sections_article_order ON article_sections (article_id, section_order);",
    "CREATE INDEX IF NOT EXISTS idx_article_sections_type ON article_sections (section_type);",
]


ARTICLE_CMS_POSTS_DDL = """
CREATE TABLE IF NOT EXISTS article_cms_posts (
  article_cms_post_id TEXT PRIMARY KEY,
  article_id TEXT NOT NULL,
  article_generation_run_id TEXT NOT NULL,
  cms_provider TEXT NOT NULL,
  cms_post_id TEXT NULL,
  cms_url TEXT NULL,
  cms_status TEXT NOT NULL,
  request_payload_json TEXT NULL,
  response_json TEXT NULL,
  error_message TEXT NULL,
  published_at TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
"""


ARTICLE_CMS_INDEXES_DDL = [
    "CREATE INDEX IF NOT EXISTS idx_article_cms_posts_article ON article_cms_posts (article_id);",
    "CREATE INDEX IF NOT EXISTS idx_article_cms_posts_generation_run ON article_cms_posts (article_generation_run_id);",
    "CREATE INDEX IF NOT EXISTS idx_article_cms_posts_provider_status ON article_cms_posts (cms_provider, cms_status);",
]


def ensure_article_schema(connection: Any) -> None:
    connection.execute(ARTICLE_GENERATION_RUNS_DDL)
    connection.execute(ARTICLES_DDL)
    connection.execute(ARTICLE_SECTIONS_DDL)
    connection.execute(ARTICLE_CMS_POSTS_DDL)
    for ddl in ARTICLE_INDEXES_DDL:
        connection.execute(ddl)
    for ddl in ARTICLE_CMS_INDEXES_DDL:
        connection.execute(ddl)
