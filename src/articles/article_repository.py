from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from src.articles.article_input_builder import ArticleInputBuilder
from src.articles.article_input_schema import ArticleInput, ArticleMarkedHorse
from src.articles.quick_review_template_writer import QuickReviewTemplateWriter
from src.articles.schema import ensure_article_schema
from src.articles.template_writer import TemplateArticleWriter
from src.common.sqlite_connection import sqlite_connection


HONMEI_MARK = "\u25ce"
VISIBLE_MARKS = [HONMEI_MARK, "\u25cb", "\u25b2", "\u25b3", "\u2606"]


@dataclass(frozen=True)
class SavedArticleResult:
    article_generation_run_id: str
    article_id: str
    section_count: int
    title: str
    summary: str


class ArticleRepository:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self._db_path = db_path
        self._builder = ArticleInputBuilder(db_path)
        self._writer = TemplateArticleWriter(db_path)
        self._quick_review_writer = QuickReviewTemplateWriter(
            db_path or r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db"
        )

    def save_generated_article(
        self,
        prediction_run_id: str,
        race_id: str,
        article_type: str = "agent_prediction",
        article_version: str = "article_v0.1.0",
        agent_id: str = "index_agent_v0",
        article_generation_run_id: str | None = None,
    ) -> SavedArticleResult:
        article_input = self._builder.build(
            prediction_run_id=prediction_run_id,
            race_id=race_id,
            agent_id=agent_id,
        )
        body_markdown = self._writer.render(article_input)
        title = self._build_title(article_input)
        summary = self._build_summary(article_input)
        sections = self._build_sections(article_input)

        article_generation_run_id = article_generation_run_id or build_article_generation_run_id(race_id)
        article_id = build_article_id(race_id)
        now = utc_now()

        source_versions = self._load_prediction_versions(prediction_run_id)

        with sqlite_connection(self._db_path) as connection:
            ensure_article_schema(connection)
            connection.execute(
                """
                INSERT INTO article_generation_runs (
                  article_generation_run_id, race_id, prediction_run_id, article_type, article_version,
                  source_prediction_version, source_feature_version, run_mode, status, started_at,
                  finished_at, error_message, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(article_generation_run_id) DO UPDATE SET
                  race_id=excluded.race_id,
                  prediction_run_id=excluded.prediction_run_id,
                  article_type=excluded.article_type,
                  article_version=excluded.article_version,
                  source_prediction_version=excluded.source_prediction_version,
                  source_feature_version=excluded.source_feature_version,
                  run_mode=excluded.run_mode,
                  status=excluded.status,
                  started_at=excluded.started_at,
                  finished_at=excluded.finished_at,
                  error_message=excluded.error_message,
                  updated_at=excluded.updated_at
                """,
                [
                    article_generation_run_id,
                    race_id,
                    prediction_run_id,
                    article_type,
                    article_version,
                    source_versions["prediction_version"],
                    source_versions["feature_version"],
                    "manual_template_save",
                    "running",
                    now,
                    None,
                    None,
                    now,
                    now,
                ],
            )
            connection.execute(
                "DELETE FROM article_sections WHERE article_id IN (SELECT article_id FROM articles WHERE article_generation_run_id = ?)",
                [article_generation_run_id],
            )
            connection.execute(
                "DELETE FROM articles WHERE article_generation_run_id = ?",
                [article_generation_run_id],
            )
            connection.execute(
                """
                INSERT INTO articles (
                  article_id, article_generation_run_id, race_id, prediction_run_id, article_type,
                  title, summary, body_markdown, status, article_version,
                  source_prediction_version, source_feature_version, generated_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    article_id,
                    article_generation_run_id,
                    race_id,
                    prediction_run_id,
                    article_type,
                    title,
                    summary,
                    body_markdown,
                    "draft",
                    article_version,
                    source_versions["prediction_version"],
                    source_versions["feature_version"],
                    now,
                    now,
                    now,
                ],
            )
            connection.executemany(
                """
                INSERT INTO article_sections (
                  article_section_id, article_id, section_order, section_type, heading,
                  content_markdown, source_agent_id, source_horse_id, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        str(uuid4()),
                        article_id,
                        section["section_order"],
                        section["section_type"],
                        section["heading"],
                        section["content_markdown"],
                        agent_id,
                        section["source_horse_id"],
                        now,
                        now,
                    )
                    for section in sections
                ],
            )
            connection.execute(
                """
                UPDATE article_generation_runs
                SET status = ?, finished_at = ?, updated_at = ?
                WHERE article_generation_run_id = ?
                """,
                ["succeeded", now, now, article_generation_run_id],
            )
            connection.commit()

        return SavedArticleResult(
            article_generation_run_id=article_generation_run_id,
            article_id=article_id,
            section_count=len(sections),
            title=title,
            summary=summary,
        )

    def save_generated_article_body(
        self,
        *,
        prediction_run_id: str,
        race_id: str,
        body_markdown: str,
        article_type: str,
        article_version: str,
        agent_id: str,
        run_mode: str,
        title: str | None = None,
        summary: str | None = None,
        article_generation_run_id: str | None = None,
    ) -> SavedArticleResult:
        article_input = self._builder.build(
            prediction_run_id=prediction_run_id,
            race_id=race_id,
            agent_id=agent_id,
        )
        title = title or self._build_title(article_input)
        summary = summary or self._build_summary(article_input)
        article_generation_run_id = article_generation_run_id or build_article_generation_run_id(race_id)
        article_id = build_article_id(race_id)
        now = utc_now()
        source_versions = self._load_prediction_versions(prediction_run_id)

        with sqlite_connection(self._db_path) as connection:
            ensure_article_schema(connection)
            connection.execute(
                """
                INSERT INTO article_generation_runs (
                  article_generation_run_id, race_id, prediction_run_id, article_type, article_version,
                  source_prediction_version, source_feature_version, run_mode, status, started_at,
                  finished_at, error_message, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(article_generation_run_id) DO UPDATE SET
                  race_id=excluded.race_id,
                  prediction_run_id=excluded.prediction_run_id,
                  article_type=excluded.article_type,
                  article_version=excluded.article_version,
                  source_prediction_version=excluded.source_prediction_version,
                  source_feature_version=excluded.source_feature_version,
                  run_mode=excluded.run_mode,
                  status=excluded.status,
                  started_at=excluded.started_at,
                  finished_at=excluded.finished_at,
                  error_message=excluded.error_message,
                  updated_at=excluded.updated_at
                """,
                [
                    article_generation_run_id,
                    race_id,
                    prediction_run_id,
                    article_type,
                    article_version,
                    source_versions["prediction_version"],
                    source_versions["feature_version"],
                    run_mode,
                    "running",
                    now,
                    None,
                    None,
                    now,
                    now,
                ],
            )
            connection.execute(
                "DELETE FROM article_sections WHERE article_id IN (SELECT article_id FROM articles WHERE article_generation_run_id = ?)",
                [article_generation_run_id],
            )
            connection.execute(
                "DELETE FROM articles WHERE article_generation_run_id = ?",
                [article_generation_run_id],
            )
            connection.execute(
                """
                INSERT INTO articles (
                  article_id, article_generation_run_id, race_id, prediction_run_id, article_type,
                  title, summary, body_markdown, status, article_version,
                  source_prediction_version, source_feature_version, generated_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    article_id,
                    article_generation_run_id,
                    race_id,
                    prediction_run_id,
                    article_type,
                    title,
                    summary,
                    body_markdown,
                    "draft",
                    article_version,
                    source_versions["prediction_version"],
                    source_versions["feature_version"],
                    now,
                    now,
                    now,
                ],
            )
            connection.execute(
                """
                INSERT INTO article_sections (
                  article_section_id, article_id, section_order, section_type, heading,
                  content_markdown, source_agent_id, source_horse_id, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    str(uuid4()),
                    article_id,
                    1,
                    "llm_body",
                    "本文",
                    body_markdown,
                    agent_id,
                    None,
                    now,
                    now,
                ],
            )
            connection.execute(
                """
                UPDATE article_generation_runs
                SET status = ?, finished_at = ?, updated_at = ?
                WHERE article_generation_run_id = ?
                """,
                ["succeeded", now, now, article_generation_run_id],
            )
            connection.commit()

        return SavedArticleResult(
            article_generation_run_id=article_generation_run_id,
            article_id=article_id,
            section_count=1,
            title=title,
            summary=summary,
        )

    def save_quick_review_article(
        self,
        quick_validation_run_id: str,
        article_version: str = "quick_review_article_v0.1.0",
        article_generation_run_id: str | None = None,
    ) -> SavedArticleResult:
        article_input = self._quick_review_writer.build_article_input(quick_validation_run_id)
        body_markdown = self._quick_review_writer.render(article_input)
        quick_validation = article_input["quick_validation"]
        result_summary = article_input["result_summary"]
        race = article_input["race"]

        race_id = quick_validation["race_id"]
        prediction_run_id = quick_validation["prediction_run_id"]
        title = f"{race['date']} {race['course_name']} {race['race_number']}R {race['race_name']} 速報振り返り"
        summary = result_summary["quick_review_summary"] or "速報振り返り"
        sections = build_quick_review_sections(article_input)

        article_generation_run_id = article_generation_run_id or build_quick_review_article_generation_run_id(race_id)
        article_id = build_quick_review_article_id(race_id)
        now = utc_now()
        source_versions = self._load_prediction_versions(prediction_run_id)

        with sqlite_connection(self._db_path) as connection:
            ensure_article_schema(connection)
            connection.execute(
                """
                INSERT INTO article_generation_runs (
                  article_generation_run_id, race_id, prediction_run_id, article_type, article_version,
                  source_prediction_version, source_feature_version, run_mode, status, started_at,
                  finished_at, error_message, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(article_generation_run_id) DO UPDATE SET
                  race_id=excluded.race_id,
                  prediction_run_id=excluded.prediction_run_id,
                  article_type=excluded.article_type,
                  article_version=excluded.article_version,
                  source_prediction_version=excluded.source_prediction_version,
                  source_feature_version=excluded.source_feature_version,
                  run_mode=excluded.run_mode,
                  status=excluded.status,
                  started_at=excluded.started_at,
                  finished_at=excluded.finished_at,
                  error_message=excluded.error_message,
                  updated_at=excluded.updated_at
                """,
                [
                    article_generation_run_id,
                    race_id,
                    prediction_run_id,
                    "quick_review",
                    article_version,
                    source_versions["prediction_version"],
                    source_versions["feature_version"],
                    "manual_quick_review_save",
                    "running",
                    now,
                    None,
                    None,
                    now,
                    now,
                ],
            )
            connection.execute(
                "DELETE FROM article_sections WHERE article_id IN (SELECT article_id FROM articles WHERE article_generation_run_id = ?)",
                [article_generation_run_id],
            )
            connection.execute(
                "DELETE FROM articles WHERE article_generation_run_id = ?",
                [article_generation_run_id],
            )
            connection.execute(
                """
                INSERT INTO articles (
                  article_id, article_generation_run_id, race_id, prediction_run_id, article_type,
                  title, summary, body_markdown, status, article_version,
                  source_prediction_version, source_feature_version, generated_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    article_id,
                    article_generation_run_id,
                    race_id,
                    prediction_run_id,
                    "quick_review",
                    title,
                    summary,
                    body_markdown,
                    "draft",
                    article_version,
                    source_versions["prediction_version"],
                    source_versions["feature_version"],
                    now,
                    now,
                    now,
                ],
            )
            connection.executemany(
                """
                INSERT INTO article_sections (
                  article_section_id, article_id, section_order, section_type, heading,
                  content_markdown, source_agent_id, source_horse_id, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        str(uuid4()),
                        article_id,
                        section["section_order"],
                        section["section_type"],
                        section["heading"],
                        section["content_markdown"],
                        "quick_review",
                        section.get("source_horse_id"),
                        now,
                        now,
                    )
                    for section in sections
                ],
            )
            connection.execute(
                """
                UPDATE article_generation_runs
                SET status = ?, finished_at = ?, updated_at = ?
                WHERE article_generation_run_id = ?
                """,
                ["succeeded", now, now, article_generation_run_id],
            )
            connection.commit()

        return SavedArticleResult(
            article_generation_run_id=article_generation_run_id,
            article_id=article_id,
            section_count=len(sections),
            title=title,
            summary=summary,
        )

    def _load_prediction_versions(self, prediction_run_id: str) -> dict[str, str | None]:
        with sqlite_connection(self._db_path) as connection:
            row = connection.execute(
                """
                SELECT prediction_version, feature_version
                FROM prediction_runs
                WHERE prediction_run_id = ?
                """,
                [prediction_run_id],
            ).fetchone()
        if row is None:
            return {"prediction_version": None, "feature_version": None}
        return {
            "prediction_version": row["prediction_version"],
            "feature_version": row["feature_version"],
        }

    @staticmethod
    def _build_title(article_input: ArticleInput) -> str:
        race = article_input.race
        return f"{race.date} {race.course_name} {race.race_number}R {race.race_name} 予想"

    @staticmethod
    def _build_summary(article_input: ArticleInput) -> str:
        summary = article_input.article_context.recommended_summary
        caution = article_input.article_context.caution_summary
        if caution:
            return f"{summary} / {caution}"
        return summary

    def _build_sections(self, article_input: ArticleInput) -> list[dict[str, Any]]:
        marked_horses = article_input.marked_horses
        context = article_input.article_context
        sections: list[dict[str, Any]] = [
            {
                "section_order": 1,
                "section_type": "race_overview",
                "heading": "レース概要",
                "content_markdown": self._render_race_overview(article_input),
                "source_horse_id": None,
            },
            {
                "section_order": 2,
                "section_type": "marks",
                "heading": "印一覧",
                "content_markdown": self._render_mark_lines(marked_horses),
                "source_horse_id": None,
            },
        ]

        honmei = self._find_mark(marked_horses, HONMEI_MARK)
        sections.append(
            {
                "section_order": 3,
                "section_type": "honmei",
                "heading": "本命理由",
                "content_markdown": self._writer._build_honmei_text(marked_horses, context.low_confidence_race),
                "source_horse_id": None if honmei is None else honmei.horse_id,
            }
        )

        taikou = self._find_mark(marked_horses, "\u25cb")
        sections.append(
            {
                "section_order": 4,
                "section_type": "taikou",
                "heading": "対抗理由",
                "content_markdown": self._writer._build_taikou_text(marked_horses, context.low_confidence_race),
                "source_horse_id": None if taikou is None else taikou.horse_id,
            }
        )

        value_horse = self._find_mark(marked_horses, "\u25b2") or self._find_mark(marked_horses, "\u2606")
        sections.append(
            {
                "section_order": 5,
                "section_type": "value",
                "heading": "妙味候補",
                "content_markdown": self._writer._build_value_text(marked_horses),
                "source_horse_id": None if value_horse is None else value_horse.horse_id,
            }
        )

        if context.caution_summary or context.low_confidence_race:
            sections.append(
                {
                    "section_order": 6,
                    "section_type": "caution",
                    "heading": "注意点",
                    "content_markdown": "\n".join(self._writer._build_caution_lines(context)),
                    "source_horse_id": None,
                }
            )

        sections.append(
            {
                "section_order": len(sections) + 1,
                "section_type": "summary",
                "heading": "まとめ",
                "content_markdown": self._writer._build_summary_text(article_input),
                "source_horse_id": None,
            }
        )
        return sections

    @staticmethod
    def _render_race_overview(article_input: ArticleInput) -> str:
        race = article_input.race
        return (
            f"- レースID: {race.race_id}\n"
            f"- 日付: {race.date}\n"
            f"- 競馬場: {race.course_name}\n"
            f"- レース番号: {race.race_number}R\n"
            f"- レース名: {race.race_name}\n"
            f"- 条件: {race.surface} {race.distance}m / 馬場 {race.track_condition}"
        )

    @staticmethod
    def _render_mark_lines(marked_horses: list[ArticleMarkedHorse]) -> str:
        if not marked_horses:
            return "印付きの出走馬はありません。"
        lines: list[str] = []
        for horse in marked_horses:
            lines.append(
                f"- {horse.mark} {horse.horse_name} "
                f"(人気 {format_optional_int(horse.popularity)}, オッズ {format_optional_float(horse.win_odds)}, "
                f"strength {format_optional_float(horse.strength_score)}, value {format_optional_float(horse.value_score)})"
            )
        return "\n".join(lines)

    @staticmethod
    def _find_mark(marked_horses: list[ArticleMarkedHorse], mark: str) -> ArticleMarkedHorse | None:
        for horse in marked_horses:
            if horse.mark == mark:
                return horse
        return None


def build_article_generation_run_id(race_id: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"article_v0_1_0_{race_id}_{stamp}"


def build_article_id(race_id: str) -> str:
    return f"article_{race_id}_{uuid4().hex[:8]}"


def build_quick_review_article_generation_run_id(race_id: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"quick_review_article_v0_1_0_{race_id}_{stamp}"


def build_quick_review_article_id(race_id: str) -> str:
    return f"quick_review_article_{race_id}_{uuid4().hex[:8]}"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def format_optional_int(value: int | None) -> str:
    return "-" if value is None else str(value)


def format_optional_float(value: float | None) -> str:
    if value is None:
        return "-"
    return f"{value:.1f}"


def build_quick_review_sections(article_input: dict[str, Any]) -> list[dict[str, Any]]:
    summary = article_input["result_summary"]
    marked = article_input["marked_predictions"]
    top_finishers = article_input["top_finishers"]
    payouts = article_input["payouts"]

    sections = [
        {
            "section_order": 1,
            "section_type": "quick_result_summary",
            "heading": "速報判定",
            "content_markdown": summary["quick_review_summary"] or "",
            "source_horse_id": summary["top_pick_horse_id"],
        },
        {
            "section_order": 2,
            "section_type": "quick_mark_results",
            "heading": "予想印と速報結果",
            "content_markdown": "\n".join(render_quick_mark_lines(marked)),
            "source_horse_id": None,
        },
        {
            "section_order": 3,
            "section_type": "quick_top_finishers",
            "heading": "レース上位",
            "content_markdown": "\n".join(render_quick_top_finisher_lines(top_finishers)),
            "source_horse_id": None,
        },
    ]
    if payouts:
        sections.append(
            {
                "section_order": 4,
                "section_type": "quick_payouts",
                "heading": "速報払戻",
                "content_markdown": "\n".join(render_quick_payout_lines(payouts)),
                "source_horse_id": None,
            }
        )
    sections.append(
        {
            "section_order": len(sections) + 1,
            "section_type": "quick_disclaimer",
            "heading": "注意書き",
            "content_markdown": "この振り返りはJRA-VAN速報系データをもとにした暫定判定です。正式な検証は、後日Core DBの正式結果更新後に行います。",
            "source_horse_id": None,
        }
    )
    return sections


def render_quick_mark_lines(marked: list[dict[str, Any]]) -> list[str]:
    if not marked:
        return ["- 印付きの馬がありません。"]
    return [
        (
            f"- {row['mark']} {row['horse_name']}: "
            f"速報{format_quick_finish(row.get('finish_position'))} / "
            f"人気 {format_any(row.get('popularity'))} / "
            f"単勝 {format_any(row.get('win_odds'))}"
        )
        for row in marked
    ]


def render_quick_top_finisher_lines(top_finishers: list[dict[str, Any]]) -> list[str]:
    if not top_finishers:
        return ["- 速報結果がありません。"]
    return [
        (
            f"- {format_quick_finish(row.get('finish_position'))}: {row.get('horse_name')} "
            f"(馬番 {format_any(row.get('horse_no'))}, 人気 {format_any(row.get('popularity'))}, "
            f"単勝 {format_any(row.get('win_odds'))})"
        )
        for row in top_finishers[:5]
    ]


def render_quick_payout_lines(payouts: list[dict[str, Any]]) -> list[str]:
    return [
        f"- {row['bet_type']} {row['selection_key']}: {format_yen(row.get('payout'))}"
        for row in payouts
    ]


def format_quick_finish(value: object) -> str:
    if value is None:
        return "着順なし"
    return f"{value}着"


def format_any(value: object) -> str:
    return "-" if value is None else str(value)


def format_yen(value: object) -> str:
    if value is None:
        return "-"
    try:
        return f"{int(value):,}円"
    except (TypeError, ValueError):
        return str(value)
