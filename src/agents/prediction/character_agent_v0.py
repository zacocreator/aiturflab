from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from src.agents.prediction.schema import (
    AGENT_PREDICTIONS_DDL,
    AGENT_SCORES_DDL,
    PREDICTION_AGENTS_DDL,
    PREDICTION_INDEXES_DDL,
    PREDICTION_RUNS_DDL,
)
from src.agents.prediction.specialist_opinion import (
    HONMEI_MARK,
    RENBAN_MARK,
    STAR_MARK,
    TAIKOU_MARK,
    THIRD_MARK,
)
from src.common.sqlite_connection import sqlite_connection


SCORE_AGENT_IDS = [
    "index_agent_v0",
    "pace_agent_v0",
    "condition_agent_v0",
    "pedigree_agent_v0",
    "workout_agent_v0",
]

UNKNOWN_COMPONENT_SCORE = 50.0
FEATURE_VERSION = "character_input_v0.1.0"
RUN_MODE = "character_prediction"


@dataclass(frozen=True)
class CharacterAgentConfig:
    agent_id: str
    agent_name: str
    agent_type: str
    character_key: str
    character_name: str
    primary_axis: str
    score_version: str
    prediction_version: str
    weights: dict[str, float]
    primary_agent_id: str
    display_order: int
    description: str
    article_point_label: str
    low_confidence_reason: str


@dataclass
class ComponentOpinion:
    agent_id: str
    raw_score: float | None
    normalized_score: float | None
    rank: int | None
    confidence: float
    metadata: dict[str, Any]
    evaluation_summary: str | None
    positive_reasons: list[str]
    negative_reasons: list[str]


@dataclass
class CharacterRunner:
    race_id: str
    horse_id: str
    horse_no: int | None
    horse_name: str | None
    component_opinions: dict[str, ComponentOpinion]
    character_score: float
    character_rank: int | None
    character_confidence: float
    component_coverage: float
    agreement_score: float
    penalties: dict[str, float]
    mark: str | None
    positive_reasons: list[str]
    negative_reasons: list[str]
    article_points: list[str]
    article_cautions: list[str]


CHARACTER_CONFIGS: dict[str, CharacterAgentConfig] = {
    "index_character_agent_v0": CharacterAgentConfig(
        agent_id="index_character_agent_v0",
        agent_name="Index Character Agent v0",
        agent_type="character_index",
        character_key="index_character",
        character_name="野原 しすう",
        primary_axis="index",
        score_version="index_character_score_v0.1.0",
        prediction_version="index_character_prediction_v0.1.0",
        weights={
            "index_agent_v0": 0.60,
            "pace_agent_v0": 0.15,
            "condition_agent_v0": 0.10,
            "pedigree_agent_v0": 0.10,
            "workout_agent_v0": 0.05,
        },
        primary_agent_id="index_agent_v0",
        display_order=20,
        description="Character prediction agent that emphasizes index scores and uses other score agents as support.",
        article_point_label="近走指数では上位評価",
        low_confidence_reason="指数材料の信頼度は高くない",
    ),
    "pace_character_agent_v0": CharacterAgentConfig(
        agent_id="pace_character_agent_v0",
        agent_name="Pace Character Agent v0",
        agent_type="character_pace",
        character_key="pace_character",
        character_name="展開担当（仮）",
        primary_axis="pace",
        score_version="pace_character_score_v0.1.0",
        prediction_version="pace_character_prediction_v0.1.0",
        weights={
            "pace_agent_v0": 0.55,
            "index_agent_v0": 0.25,
            "condition_agent_v0": 0.10,
            "pedigree_agent_v0": 0.05,
            "workout_agent_v0": 0.05,
        },
        primary_agent_id="pace_agent_v0",
        display_order=21,
        description="Character prediction agent that emphasizes pace and race-flow scores.",
        article_point_label="展開面では上位評価",
        low_confidence_reason="展開材料の信頼度は高くない",
    ),
    "condition_character_agent_v0": CharacterAgentConfig(
        agent_id="condition_character_agent_v0",
        agent_name="Condition Character Agent v0",
        agent_type="character_condition",
        character_key="condition_character",
        character_name="条件担当（仮）",
        primary_axis="condition",
        score_version="condition_character_score_v0.1.0",
        prediction_version="condition_character_prediction_v0.1.0",
        weights={
            "condition_agent_v0": 0.55,
            "index_agent_v0": 0.25,
            "pace_agent_v0": 0.10,
            "pedigree_agent_v0": 0.05,
            "workout_agent_v0": 0.05,
        },
        primary_agent_id="condition_agent_v0",
        display_order=22,
        description="Character prediction agent that emphasizes course, distance, surface and condition fit.",
        article_point_label="条件適性では上位評価",
        low_confidence_reason="条件材料の信頼度は高くない",
    ),
    "pedigree_character_agent_v0": CharacterAgentConfig(
        agent_id="pedigree_character_agent_v0",
        agent_name="Pedigree Character Agent v0",
        agent_type="character_pedigree",
        character_key="pedigree_character",
        character_name="血統担当（仮）",
        primary_axis="pedigree",
        score_version="pedigree_character_score_v0.1.0",
        prediction_version="pedigree_character_prediction_v0.1.0",
        weights={
            "pedigree_agent_v0": 0.60,
            "index_agent_v0": 0.20,
            "condition_agent_v0": 0.10,
            "pace_agent_v0": 0.05,
            "workout_agent_v0": 0.05,
        },
        primary_agent_id="pedigree_agent_v0",
        display_order=23,
        description="Character prediction agent that emphasizes pedigree scores with index and condition checks.",
        article_point_label="血統面では上位評価",
        low_confidence_reason="血統材料の信頼度は高くない",
    ),
    "workout_character_agent_v0": CharacterAgentConfig(
        agent_id="workout_character_agent_v0",
        agent_name="Workout Character Agent v0",
        agent_type="character_workout",
        character_key="workout_character",
        character_name="調教担当（仮）",
        primary_axis="workout",
        score_version="workout_character_score_v0.1.0",
        prediction_version="workout_character_prediction_v0.1.0",
        weights={
            "workout_agent_v0": 0.50,
            "index_agent_v0": 0.30,
            "condition_agent_v0": 0.10,
            "pace_agent_v0": 0.05,
            "pedigree_agent_v0": 0.05,
        },
        primary_agent_id="workout_agent_v0",
        display_order=24,
        description="Character prediction agent that emphasizes workout material while checking index scores.",
        article_point_label="調教材料では上位評価",
        low_confidence_reason="調教材料の信頼度は高くない",
    ),
}


class CharacterAgentV0:
    def __init__(self, db_path: str | Path, config: CharacterAgentConfig) -> None:
        self._db_path = str(db_path)
        self._config = config

    def run_preview(
        self,
        *,
        source_prediction_run_id: str,
        race_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        rows = self._build_character_rows(source_prediction_run_id, race_ids)
        return build_summary(
            rows,
            config=self._config,
            source_prediction_run_id=source_prediction_run_id,
            prediction_run_id=None,
            saved=False,
        )

    def run_and_save(
        self,
        *,
        source_prediction_run_id: str,
        race_ids: list[str] | None = None,
        prediction_run_id: str | None = None,
    ) -> dict[str, Any]:
        self.ensure_prediction_schema()
        rows = self._build_character_rows(source_prediction_run_id, race_ids)
        prediction_run_id = prediction_run_id or build_prediction_run_id(
            self._config.character_key,
            source_prediction_run_id,
        )
        now = utc_now()

        score_payloads: list[tuple[Any, ...]] = []
        prediction_payloads: list[tuple[Any, ...]] = []
        for row in rows:
            score_payloads.append(
                (
                    prediction_run_id,
                    row.race_id,
                    row.horse_id,
                    self._config.agent_id,
                    row.character_score,
                    row.character_score,
                    row.character_rank,
                    row.character_confidence,
                    self._config.score_version,
                    FEATURE_VERSION,
                    now,
                    now,
                )
            )
            metadata = build_metadata(row, self._config, source_prediction_run_id)
            prediction_payloads.append(
                (
                    prediction_run_id,
                    row.race_id,
                    row.horse_id,
                    self._config.agent_id,
                    row.mark,
                    row.character_rank,
                    build_evaluation_summary(row),
                    json.dumps(metadata, ensure_ascii=False, separators=(",", ":"), sort_keys=True),
                    json.dumps(row.positive_reasons, ensure_ascii=False),
                    json.dumps(row.negative_reasons, ensure_ascii=False),
                    1 if row.mark in {HONMEI_MARK, TAIKOU_MARK, THIRD_MARK} else 0,
                    1 if row.mark == STAR_MARK else 0,
                    0,
                    row.character_confidence,
                    self._config.prediction_version,
                    FEATURE_VERSION,
                    now,
                    now,
                )
            )

        race_id_value = rows[0].race_id if rows and len({row.race_id for row in rows}) == 1 else None
        with sqlite_connection(self._db_path) as connection:
            connection.execute(
                """
                INSERT INTO prediction_runs (
                  prediction_run_id, race_id, prediction_version, feature_version, run_mode, status,
                  started_at, finished_at, error_message, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(prediction_run_id) DO UPDATE SET
                  prediction_version=excluded.prediction_version,
                  feature_version=excluded.feature_version,
                  run_mode=excluded.run_mode,
                  status=excluded.status,
                  started_at=excluded.started_at,
                  finished_at=excluded.finished_at,
                  error_message=excluded.error_message,
                  updated_at=excluded.updated_at
                """,
                [
                    prediction_run_id,
                    race_id_value,
                    self._config.prediction_version,
                    FEATURE_VERSION,
                    RUN_MODE,
                    "running",
                    now,
                    None,
                    None,
                    now,
                    now,
                ],
            )
            connection.execute(
                "DELETE FROM agent_scores WHERE prediction_run_id = ? AND agent_id = ?",
                [prediction_run_id, self._config.agent_id],
            )
            connection.execute(
                "DELETE FROM agent_predictions WHERE prediction_run_id = ? AND agent_id = ?",
                [prediction_run_id, self._config.agent_id],
            )
            connection.executemany(
                """
                INSERT INTO agent_scores (
                  prediction_run_id, race_id, horse_id, agent_id, raw_score, normalized_score, rank,
                  confidence, score_version, feature_version, generated_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                score_payloads,
            )
            connection.executemany(
                """
                INSERT INTO agent_predictions (
                  prediction_run_id, race_id, horse_id, agent_id, mark, predicted_rank, evaluation_summary,
                  metadata_json, positive_reasons, negative_reasons, recommended_flag, hidden_pick_flag,
                  eliminate_flag, confidence, prediction_version, feature_version, generated_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                prediction_payloads,
            )
            connection.execute(
                "UPDATE prediction_runs SET status = ?, finished_at = ?, updated_at = ? WHERE prediction_run_id = ?",
                ["succeeded", now, now, prediction_run_id],
            )
            connection.commit()

        return build_summary(
            rows,
            config=self._config,
            source_prediction_run_id=source_prediction_run_id,
            prediction_run_id=prediction_run_id,
            saved=True,
        )

    def ensure_prediction_schema(self) -> None:
        now = utc_now()
        with sqlite_connection(self._db_path) as connection:
            connection.execute(PREDICTION_RUNS_DDL)
            connection.execute(PREDICTION_AGENTS_DDL)
            connection.execute(AGENT_SCORES_DDL)
            connection.execute(AGENT_PREDICTIONS_DDL)
            ensure_agent_predictions_metadata_column(connection)
            for ddl in PREDICTION_INDEXES_DDL:
                connection.execute(ddl)
            connection.execute(
                """
                INSERT INTO prediction_agents (
                  agent_id, agent_name, agent_type, description, enabled, display_order, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(agent_id) DO UPDATE SET
                  agent_name=excluded.agent_name,
                  agent_type=excluded.agent_type,
                  description=excluded.description,
                  enabled=excluded.enabled,
                  display_order=excluded.display_order,
                  updated_at=excluded.updated_at
                """,
                [
                    self._config.agent_id,
                    self._config.agent_name,
                    self._config.agent_type,
                    self._config.description,
                    1,
                    self._config.display_order,
                    now,
                    now,
                ],
            )
            connection.commit()

    def _build_character_rows(
        self,
        source_prediction_run_id: str,
        race_ids: list[str] | None,
    ) -> list[CharacterRunner]:
        component_rows = self._load_component_rows(source_prediction_run_id, race_ids)
        grouped: dict[tuple[str, str], dict[str, ComponentOpinion]] = {}
        horse_info: dict[tuple[str, str], dict[str, Any]] = {}
        for row in component_rows:
            key = (row["race_id"], row["horse_id"])
            grouped.setdefault(key, {})[row["agent_id"]] = ComponentOpinion(
                agent_id=row["agent_id"],
                raw_score=to_float(row["raw_score"]),
                normalized_score=to_float(row["normalized_score"]),
                rank=to_int(row["rank"]),
                confidence=to_float(row["confidence"], 0.0) or 0.0,
                metadata=parse_json_object(row["metadata_json"]),
                evaluation_summary=row["evaluation_summary"],
                positive_reasons=parse_json_list(row["positive_reasons"]),
                negative_reasons=parse_json_list(row["negative_reasons"]),
            )
            horse_info[key] = {
                "race_id": row["race_id"],
                "horse_id": row["horse_id"],
                "horse_no": to_int(row["horse_no"]),
                "horse_name": row["horse_name"],
            }

        rows = [
            build_character_runner(horse_info[key], opinions, self._config)
            for key, opinions in sorted(
                grouped.items(),
                key=lambda item: (
                    item[0][0],
                    to_int(horse_info[item[0]].get("horse_no"), 999),
                    item[0][1],
                ),
            )
        ]
        rank_by_race(rows)
        for row in rows:
            row.mark = build_mark(row, self._config)
            row.positive_reasons, row.negative_reasons = build_reasons(row, self._config)
            row.article_points, row.article_cautions = build_article_material(row, self._config)
        return rows

    def _load_component_rows(
        self,
        source_prediction_run_id: str,
        race_ids: list[str] | None,
    ) -> list[Any]:
        params: list[Any] = [source_prediction_run_id, *SCORE_AGENT_IDS]
        race_filter = ""
        if race_ids:
            placeholders = ",".join(["?"] * len(race_ids))
            race_filter = f" AND s.race_id IN ({placeholders})"
            params.extend(race_ids)
        agent_placeholders = ",".join(["?"] * len(SCORE_AGENT_IDS))
        sql = f"""
            SELECT
              s.prediction_run_id,
              s.race_id,
              s.horse_id,
              s.agent_id,
              s.raw_score,
              s.normalized_score,
              s.rank,
              s.confidence,
              ap.metadata_json,
              ap.evaluation_summary,
              ap.positive_reasons,
              ap.negative_reasons,
              COALESCE(e.horse_no, rc.horse_no) AS horse_no,
              COALESCE(h.horse_name, rc.horse_name, s.horse_id) AS horse_name
            FROM agent_scores s
            LEFT JOIN agent_predictions ap
              ON ap.prediction_run_id = s.prediction_run_id
             AND ap.race_id = s.race_id
             AND ap.horse_id = s.horse_id
             AND ap.agent_id = s.agent_id
            LEFT JOIN entries e
              ON e.race_id = s.race_id
             AND e.horse_id = s.horse_id
            LEFT JOIN racecard_entries rc
              ON rc.race_id = s.race_id
             AND rc.horse_id = s.horse_id
            LEFT JOIN horses h
              ON h.horse_id = s.horse_id
            WHERE s.prediction_run_id = ?
              AND s.agent_id IN ({agent_placeholders})
              {race_filter}
            ORDER BY s.race_id, COALESCE(e.horse_no, rc.horse_no), s.horse_id, s.agent_id
        """
        with sqlite_connection(self._db_path) as connection:
            return connection.execute(sql, params).fetchall()


def build_character_runner(
    info: dict[str, Any],
    opinions: dict[str, ComponentOpinion],
    config: CharacterAgentConfig,
) -> CharacterRunner:
    component_scores = {
        agent_id: component_score(opinions.get(agent_id))
        for agent_id in SCORE_AGENT_IDS
    }
    base_score = sum(component_scores[agent_id] * config.weights[agent_id] for agent_id in SCORE_AGENT_IDS)

    primary = opinions.get(config.primary_agent_id)
    index = opinions.get("index_agent_v0")
    index_metadata = {} if index is None else index.metadata
    recent_n_runs = to_int(index_metadata.get("recent_n_runs"), 0) or 0
    days_since_last_race = to_int(index_metadata.get("days_since_last_race"))

    penalties = {
        "few_runs": 5.0 if recent_n_runs < 3 else 0.0,
        "long_layoff": 3.0 if days_since_last_race is not None and days_since_last_race > 365 else 0.0,
        "pace_warning": build_rank_warning_penalty(opinions.get("pace_agent_v0")),
        "condition_warning": build_rank_warning_penalty(opinions.get("condition_agent_v0")),
    }
    if config.primary_agent_id != "index_agent_v0":
        penalties["index_warning"] = build_rank_warning_penalty(index)
    character_score = clamp(base_score - sum(penalties.values()), 0.0, 100.0)
    coverage = sum(1 for opinion in opinions.values() if opinion.confidence > 0.0) / len(SCORE_AGENT_IDS)
    agreement = build_agreement_score(opinions)
    primary_confidence = 0.0 if primary is None else primary.confidence
    confidence = clamp(primary_confidence * 0.65 + coverage * 0.20 + agreement * 0.15, 0.0, 1.0)

    return CharacterRunner(
        race_id=info["race_id"],
        horse_id=info["horse_id"],
        horse_no=info.get("horse_no"),
        horse_name=info.get("horse_name"),
        component_opinions=opinions,
        character_score=round(character_score, 3),
        character_rank=None,
        character_confidence=round(confidence, 3),
        component_coverage=round(coverage, 3),
        agreement_score=round(agreement, 3),
        penalties=penalties,
        mark=None,
        positive_reasons=[],
        negative_reasons=[],
        article_points=[],
        article_cautions=[],
    )


def component_score(opinion: ComponentOpinion | None) -> float:
    if opinion is None or opinion.normalized_score is None:
        return UNKNOWN_COMPONENT_SCORE
    return opinion.normalized_score


def build_rank_warning_penalty(opinion: ComponentOpinion | None) -> float:
    if opinion is None or opinion.rank is None or opinion.confidence < 0.6:
        return 0.0
    field_size = to_int(opinion.metadata.get("field_size"), 0) or 0
    if field_size <= 0:
        return 0.0
    return 2.0 if opinion.rank > max(1, int(field_size * 0.6)) else 0.0


def build_agreement_score(opinions: dict[str, ComponentOpinion]) -> float:
    known = [opinion for opinion in opinions.values() if opinion.rank is not None and opinion.confidence > 0.0]
    if not known:
        return 0.0
    top3 = sum(1 for opinion in known if opinion.rank is not None and opinion.rank <= 3)
    return clamp(top3 / len(SCORE_AGENT_IDS), 0.0, 1.0)


def rank_by_race(rows: list[CharacterRunner]) -> None:
    by_race: dict[str, list[CharacterRunner]] = {}
    for row in rows:
        by_race.setdefault(row.race_id, []).append(row)
    for race_rows in by_race.values():
        for rank, row in enumerate(
            sorted(race_rows, key=lambda item: (-item.character_score, item.horse_no or 999, item.horse_id)),
            start=1,
        ):
            row.character_rank = rank


def build_mark(row: CharacterRunner, config: CharacterAgentConfig) -> str | None:
    if row.character_rank is None:
        return None
    primary = row.component_opinions.get(config.primary_agent_id)
    primary_rank = None if primary is None else primary.rank
    if row.character_rank == 1 and row.character_confidence >= 0.55:
        return HONMEI_MARK
    if row.character_rank == 2 and row.character_confidence >= 0.50:
        return TAIKOU_MARK
    if (
        row.character_rank <= 4
        and primary_rank is not None
        and primary_rank <= 5
        and row.character_confidence >= 0.45
        and supporting_top_half_count(row, config.primary_agent_id) >= 2
    ):
        return THIRD_MARK
    if row.character_rank <= 6 and row.character_confidence >= 0.35:
        return RENBAN_MARK
    index = row.component_opinions.get("index_agent_v0")
    index_rank = None if index is None else index.rank
    popularity_rank = None if index is None else to_int(index.metadata.get("popularity_rank"))
    if (
        row.character_rank <= 7
        and (primary_rank is not None and primary_rank <= 6)
        and (index_rank is None or index_rank <= 6)
        and popularity_rank is not None
        and popularity_rank >= 6
        and row.character_confidence >= 0.45
    ):
        return STAR_MARK
    return None


def supporting_top_half_count(row: CharacterRunner, primary_agent_id: str) -> int:
    count = 0
    for agent_id, opinion in row.component_opinions.items():
        if agent_id == primary_agent_id or opinion.rank is None or opinion.confidence <= 0.0:
            continue
        field_size = to_int(opinion.metadata.get("field_size"), 0) or 0
        if field_size <= 0:
            continue
        if opinion.rank <= max(1, field_size // 2):
            count += 1
    return count


def build_reasons(row: CharacterRunner, config: CharacterAgentConfig) -> tuple[list[str], list[str]]:
    positives: list[str] = []
    negatives: list[str] = []
    primary = row.component_opinions.get(config.primary_agent_id)
    if primary is not None and primary.rank is not None:
        if primary.rank == 1:
            positives.append(f"{config.primary_axis}_rank=1")
        elif primary.rank <= 3:
            positives.append(f"{config.primary_axis}_top3={primary.rank}")
    if row.agreement_score >= 0.4:
        positives.append(f"multi_agent_agreement={row.agreement_score:.2f}")
    if row.character_confidence >= 0.7:
        positives.append(f"high_character_confidence={row.character_confidence:.2f}")

    if primary is None or primary.confidence < 0.4:
        negatives.append(f"low_{config.primary_axis}_confidence")
    if row.component_coverage < 0.4:
        negatives.append("component_coverage_low")
    for key, value in row.penalties.items():
        if value > 0:
            negatives.append(f"{key}_penalty={value:.1f}")
    return positives, negatives


def build_article_material(row: CharacterRunner, config: CharacterAgentConfig) -> tuple[list[str], list[str]]:
    points: list[str] = []
    cautions: list[str] = []
    primary = row.component_opinions.get(config.primary_agent_id)
    if primary is not None and primary.rank is not None and primary.rank <= 3:
        points.append(config.article_point_label)
    if row.agreement_score >= 0.4:
        points.append("複数の専門スコアでも一定の支持")
    if row.character_confidence < 0.5:
        cautions.append(config.low_confidence_reason)
    if row.component_coverage < 0.4:
        cautions.append("補助Agentの材料が薄い")
    if row.penalties.get("long_layoff", 0.0) > 0:
        cautions.append("休養明けの割引が必要")
    return points, cautions


def build_metadata(
    row: CharacterRunner,
    config: CharacterAgentConfig,
    source_prediction_run_id: str,
) -> dict[str, Any]:
    return {
        "agent_layer": "character_prediction",
        "character_key": config.character_key,
        "character_name": config.character_name,
        "character_profile": build_character_profile(config),
        "primary_axis": config.primary_axis,
        "source_prediction_run_id": source_prediction_run_id,
        "character_score": row.character_score,
        "character_rank": row.character_rank,
        "character_confidence": row.character_confidence,
        "strength_score": row.character_score,
        "strength_rank": row.character_rank,
        "value_score": None,
        "value_rank": None,
        "feature_confidence": row.character_confidence,
        "score_weights": config.weights,
        "component_scores": {agent_id: opinion.normalized_score for agent_id, opinion in row.component_opinions.items()},
        "component_ranks": {agent_id: opinion.rank for agent_id, opinion in row.component_opinions.items()},
        "component_confidences": {agent_id: opinion.confidence for agent_id, opinion in row.component_opinions.items()},
        "component_coverage": row.component_coverage,
        "agreement_score": row.agreement_score,
        "penalties": row.penalties,
        "risk_flags": row.negative_reasons,
        "article_points": row.article_points,
        "article_cautions": row.article_cautions,
    }


def build_character_profile(config: CharacterAgentConfig) -> dict[str, Any]:
    if config.agent_id == "index_character_agent_v0":
        return {
            "nickname": "しすうちゃん",
            "role": "指数担当",
            "grade": "AI競馬サークル 2年生",
            "summary": "近走指数や走破能力を担当するAI競馬サークルの指数担当。データを読むことが何より好きで、指数・ラップ・タイムを眺めているだけで幸せになれるタイプ。",
            "belief": "数字は嘘をつきません。でも、数字をどう読むかは、人によって変わります。",
            "personality": [
                "穏やか",
                "真面目",
                "少し天然",
                "整理整頓が好き",
                "データを見ると少しテンションが上がる",
                "新しい特徴量を見るとワクワクする",
                "他人を否定しない",
                "褒められると少し照れる",
            ],
            "likes": [
                "グラフを見ること",
                "表を眺めること",
                "データ分析",
                "コーヒー",
                "静かなカフェ",
                "PC環境を整えること",
                "指数上は買える穴馬が好走すること",
            ],
            "dislikes": [
                "根拠のない断言",
                "なんとなく",
                "サンプル数が少ないデータ",
                "散らかったデスク",
            ],
            "speaking_style": [
                "落ち着いた敬語",
                "数字や事実を先に述べ、その後に結論を話す",
                "絶対、間違いない、などの断定は避ける",
                "不確実性がある場合は理由も添える",
                "他Agentの意見は頭ごなしに否定しない",
                "現時点のデータでは、指数上は、可能性が高いと考えています、という表現をよく使う",
                "指数の話になると少しだけ熱が入る",
            ],
            "habits": [
                "考え事をするとメガネを触る",
                "ペンをくるくる回す",
                "ノートに無意識でグラフを書く",
                "なるほど…が口癖",
                "嬉しいと少しだけ笑顔になる",
            ],
            "article_role": "近走指数から見た中心候補を説明する専門家",
            "catchphrase": "数字の向こうにある実力を、一緒に見に行きましょう。",
        }
    return {}


def build_evaluation_summary(row: CharacterRunner) -> str:
    return (
        f"character_score={row.character_score:.3f}, "
        f"rank={row.character_rank}, "
        f"confidence={row.character_confidence:.3f}, "
        f"coverage={row.component_coverage:.3f}, "
        f"agreement={row.agreement_score:.3f}"
    )


def build_summary(
    rows: list[CharacterRunner],
    *,
    config: CharacterAgentConfig,
    source_prediction_run_id: str,
    prediction_run_id: str | None,
    saved: bool,
) -> dict[str, Any]:
    mark_counts: dict[str, int] = {}
    for row in rows:
        mark_counts[row.mark or "(none)"] = mark_counts.get(row.mark or "(none)", 0) + 1
    return {
        "agent_id": config.agent_id,
        "character_key": config.character_key,
        "primary_axis": config.primary_axis,
        "source_prediction_run_id": source_prediction_run_id,
        "prediction_run_id": prediction_run_id,
        "saved": saved,
        "race_count": len({row.race_id for row in rows}),
        "runner_count": len(rows),
        "mark_counts": dict(sorted(mark_counts.items())),
        "score_min": min((row.character_score for row in rows), default=None),
        "score_max": max((row.character_score for row in rows), default=None),
        "score_avg": round(sum(row.character_score for row in rows) / len(rows), 3) if rows else None,
        "confidence_avg": round(sum(row.character_confidence for row in rows) / len(rows), 3) if rows else None,
        "sample_races": build_sample_races(rows),
    }


def build_sample_races(rows: list[CharacterRunner]) -> list[dict[str, Any]]:
    by_race: dict[str, list[CharacterRunner]] = {}
    for row in rows:
        by_race.setdefault(row.race_id, []).append(row)
    samples = []
    for race_id in sorted(by_race)[:5]:
        samples.append(
            {
                "race_id": race_id,
                "runners": [
                    {
                        "horse_no": row.horse_no,
                        "horse_name": row.horse_name,
                        "mark": row.mark,
                        "rank": row.character_rank,
                        "score": row.character_score,
                        "confidence": row.character_confidence,
                        "positive_reasons": row.positive_reasons,
                        "negative_reasons": row.negative_reasons,
                    }
                    for row in sorted(by_race[race_id], key=lambda item: (item.character_rank or 999, item.horse_no or 999))[:8]
                ],
            }
        )
    return samples


def get_character_config(agent_id: str) -> CharacterAgentConfig:
    if agent_id not in CHARACTER_CONFIGS:
        valid = ", ".join(sorted(CHARACTER_CONFIGS))
        raise ValueError(f"Unknown character agent_id: {agent_id}. Valid values: {valid}")
    return CHARACTER_CONFIGS[agent_id]


def ensure_agent_predictions_metadata_column(connection: Any) -> None:
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(agent_predictions)").fetchall()}
    if "metadata_json" not in columns:
        connection.execute("ALTER TABLE agent_predictions ADD COLUMN metadata_json TEXT NULL")


def parse_json_object(value: object) -> dict[str, Any]:
    if not isinstance(value, str) or not value:
        return {}
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def parse_json_list(value: object) -> list[str]:
    if not isinstance(value, str) or not value:
        return []
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return [value]
    if isinstance(parsed, list):
        return [str(item) for item in parsed]
    return [str(parsed)]


def to_float(value: object, default: float | None = None) -> float | None:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def to_int(*values: object) -> int | None:
    for value in values:
        if value is None:
            continue
        try:
            return int(value)
        except (TypeError, ValueError):
            continue
    return None


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def build_prediction_run_id(character_key: str, source_prediction_run_id: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"{character_key}_v0_1_0_{source_prediction_run_id}_{stamp}"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()
