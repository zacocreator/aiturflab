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
from src.agents.prediction.specialist_opinion import build_rank_mark
from src.common.sqlite_connection import sqlite_connection


AGENT_ID = "supervisor_character_agent_v0"
AGENT_NAME = "Supervisor Character Agent v0"
AGENT_TYPE = "supervisor_character"
SCORE_VERSION = "supervisor_character_score_v0.1.0"
PREDICTION_VERSION = "supervisor_character_prediction_v0.1.0"
FEATURE_VERSION = "supervisor_character_input_v0.1.0"
RUN_MODE = "supervisor_character_prediction"

DEFAULT_CHARACTER_WEIGHTS = {
    "index_character_agent_v0": 0.35,
    "pace_character_agent_v0": 0.20,
    "condition_character_agent_v0": 0.20,
    "pedigree_character_agent_v0": 0.15,
    "workout_character_agent_v0": 0.10,
}


@dataclass(frozen=True)
class CharacterRun:
    agent_id: str
    prediction_run_id: str


@dataclass
class CharacterComponent:
    agent_id: str
    prediction_run_id: str
    normalized_score: float | None
    raw_score: float | None
    rank: int | None
    confidence: float
    metadata: dict[str, Any]


@dataclass
class SupervisorCharacterRunner:
    race_id: str
    horse_id: str
    horse_no: int | None
    horse_name: str | None
    components: dict[str, CharacterComponent]
    raw_score: float | None
    normalized_score: float | None
    rank: int | None
    confidence: float
    agreement_rank1_count: int
    agreement_top3_count: int
    available_character_count: int
    mark: str | None


class SupervisorCharacterAgentV0:
    def __init__(self, db_path: str | Path) -> None:
        self._db_path = str(db_path)

    def run_preview(
        self,
        *,
        character_runs: list[CharacterRun],
        race_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        rows = self._build_rows(character_runs=character_runs, race_ids=race_ids)
        return build_summary(rows, character_runs, prediction_run_id=None, saved=False)

    def run_and_save(
        self,
        *,
        character_runs: list[CharacterRun],
        race_ids: list[str] | None = None,
        prediction_run_id: str | None = None,
    ) -> dict[str, Any]:
        self.ensure_prediction_schema()
        rows = self._build_rows(character_runs=character_runs, race_ids=race_ids)
        prediction_run_id = prediction_run_id or build_prediction_run_id(race_ids)
        now = utc_now()
        race_id_value = rows[0].race_id if rows and len({row.race_id for row in rows}) == 1 else None

        score_payloads: list[tuple[Any, ...]] = []
        prediction_payloads: list[tuple[Any, ...]] = []
        for row in rows:
            metadata = build_metadata(row, character_runs)
            positives, negatives = build_reasons(row)
            score_payloads.append(
                (
                    prediction_run_id,
                    row.race_id,
                    row.horse_id,
                    AGENT_ID,
                    row.raw_score,
                    row.normalized_score,
                    row.rank,
                    row.confidence,
                    SCORE_VERSION,
                    FEATURE_VERSION,
                    now,
                    now,
                )
            )
            prediction_payloads.append(
                (
                    prediction_run_id,
                    row.race_id,
                    row.horse_id,
                    AGENT_ID,
                    row.mark,
                    row.rank,
                    build_evaluation_summary(row),
                    json.dumps(metadata, ensure_ascii=False, separators=(",", ":"), sort_keys=True),
                    json.dumps(positives, ensure_ascii=False),
                    json.dumps(negatives, ensure_ascii=False),
                    1 if row.mark in {"◎", "○", "▲"} else 0,
                    1 if row.mark == "☆" else 0,
                    0,
                    row.confidence,
                    PREDICTION_VERSION,
                    FEATURE_VERSION,
                    now,
                    now,
                )
            )

        with sqlite_connection(self._db_path) as connection:
            connection.execute(
                """
                INSERT INTO prediction_runs (
                  prediction_run_id, race_id, prediction_version, feature_version, run_mode, status,
                  started_at, finished_at, error_message, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(prediction_run_id) DO UPDATE SET
                  race_id=excluded.race_id,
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
                    PREDICTION_VERSION,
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
                [prediction_run_id, AGENT_ID],
            )
            connection.execute(
                "DELETE FROM agent_predictions WHERE prediction_run_id = ? AND agent_id = ?",
                [prediction_run_id, AGENT_ID],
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

        return build_summary(rows, character_runs, prediction_run_id=prediction_run_id, saved=True)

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
                    AGENT_ID,
                    AGENT_NAME,
                    AGENT_TYPE,
                    "Supervisor character agent that combines character predictions, not raw score agents.",
                    1,
                    90,
                    now,
                    now,
                ],
            )
            connection.commit()

    def _build_rows(
        self,
        *,
        character_runs: list[CharacterRun],
        race_ids: list[str] | None,
    ) -> list[SupervisorCharacterRunner]:
        component_rows = self._load_component_rows(character_runs, race_ids)
        grouped: dict[tuple[str, str], SupervisorCharacterRunner] = {}
        for item in component_rows:
            key = (item["race_id"], item["horse_id"])
            if key not in grouped:
                grouped[key] = SupervisorCharacterRunner(
                    race_id=item["race_id"],
                    horse_id=item["horse_id"],
                    horse_no=to_int(item["horse_no"]),
                    horse_name=item["horse_name"],
                    components={},
                    raw_score=None,
                    normalized_score=None,
                    rank=None,
                    confidence=0.0,
                    agreement_rank1_count=0,
                    agreement_top3_count=0,
                    available_character_count=0,
                    mark=None,
                )
            grouped[key].components[item["agent_id"]] = CharacterComponent(
                agent_id=item["agent_id"],
                prediction_run_id=item["prediction_run_id"],
                normalized_score=to_float(item["normalized_score"]),
                raw_score=to_float(item["raw_score"]),
                rank=to_int(item["rank"]),
                confidence=to_float(item["confidence"], 0.0) or 0.0,
                metadata=parse_json_object(item["metadata_json"]),
            )

        rows = list(grouped.values())
        for row in rows:
            compute_supervisor_character_score(row)
        rank_by_race(rows)
        return sorted(rows, key=lambda row: (row.race_id, row.rank or 999, row.horse_no or 999))

    def _load_component_rows(self, character_runs: list[CharacterRun], race_ids: list[str] | None) -> list[Any]:
        if not character_runs:
            raise ValueError("character_runs is required")
        pair_clause = " OR ".join(["(s.agent_id = ? AND s.prediction_run_id = ?)"] * len(character_runs))
        params: list[Any] = []
        for run in character_runs:
            params.extend([run.agent_id, run.prediction_run_id])
        race_filter = ""
        if race_ids:
            placeholders = ",".join(["?"] * len(race_ids))
            race_filter = f" AND s.race_id IN ({placeholders})"
            params.extend(race_ids)
        sql = f"""
            SELECT
              s.prediction_run_id,
              s.agent_id,
              s.race_id,
              s.horse_id,
              s.raw_score,
              s.normalized_score,
              s.rank,
              s.confidence,
              ap.metadata_json,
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
            WHERE ({pair_clause})
              {race_filter}
            ORDER BY s.race_id, COALESCE(e.horse_no, rc.horse_no), s.horse_id, s.agent_id
        """
        with sqlite_connection(self._db_path) as connection:
            return connection.execute(sql, params).fetchall()


def compute_supervisor_character_score(row: SupervisorCharacterRunner) -> None:
    weighted_total = 0.0
    effective_weight_total = 0.0
    rank1_count = 0
    top3_count = 0
    available_count = 0
    for agent_id, base_weight in DEFAULT_CHARACTER_WEIGHTS.items():
        component = row.components.get(agent_id)
        if component is None or component.normalized_score is None or component.rank is None or component.confidence <= 0.0:
            continue
        effective_weight = base_weight * component.confidence
        weighted_total += component.normalized_score * effective_weight
        effective_weight_total += effective_weight
        available_count += 1
        if component.rank == 1:
            rank1_count += 1
        if component.rank <= 3:
            top3_count += 1

    row.available_character_count = available_count
    row.agreement_rank1_count = rank1_count
    row.agreement_top3_count = top3_count
    if effective_weight_total <= 0.0:
        row.raw_score = None
        row.confidence = 0.0
        return

    base_score = weighted_total / effective_weight_total
    agreement_bonus = min(8.0, (rank1_count * 2.5) + (top3_count * 1.0))
    row.raw_score = round(clamp(base_score + agreement_bonus, 0.0, 100.0), 3)
    coverage = effective_weight_total / sum(DEFAULT_CHARACTER_WEIGHTS.values())
    agreement_confidence = min(0.12, (rank1_count * 0.035) + (top3_count * 0.015))
    row.confidence = round(clamp(coverage + agreement_confidence, 0.0, 1.0), 3)


def rank_by_race(rows: list[SupervisorCharacterRunner]) -> None:
    by_race: dict[str, list[SupervisorCharacterRunner]] = {}
    for row in rows:
        by_race.setdefault(row.race_id, []).append(row)
    for race_rows in by_race.values():
        scored = [row for row in race_rows if row.raw_score is not None]
        scored.sort(key=lambda row: (-float(row.raw_score or 0.0), -row.confidence, row.horse_no or 999))
        values = [float(row.raw_score or 0.0) for row in scored]
        min_score = min(values) if values else None
        max_score = max(values) if values else None
        for index, row in enumerate(scored, start=1):
            row.rank = index
            if min_score is None or max_score is None or min_score == max_score:
                row.normalized_score = 50.0
            else:
                row.normalized_score = round(((float(row.raw_score or 0.0) - min_score) / (max_score - min_score)) * 100.0, 3)
            row.mark = build_rank_mark(row.rank, row.confidence, star=True)


def build_metadata(row: SupervisorCharacterRunner, character_runs: list[CharacterRun]) -> dict[str, Any]:
    return {
        "agent_layer": "supervisor_character_prediction",
        "character_key": "supervisor_character",
        "character_name": "統括担当（仮）",
        "primary_axis": "multi_character_consensus",
        "strength_score": row.raw_score,
        "strength_rank": row.rank,
        "normalized_score": row.normalized_score,
        "value_score": None,
        "value_rank": None,
        "feature_confidence": row.confidence,
        "supervisor_character_score": row.raw_score,
        "supervisor_character_rank": row.rank,
        "supervisor_character_confidence": row.confidence,
        "available_character_count": row.available_character_count,
        "agreement_rank1_count": row.agreement_rank1_count,
        "agreement_top3_count": row.agreement_top3_count,
        "input_character_runs": {run.agent_id: run.prediction_run_id for run in character_runs},
        "character_weights": DEFAULT_CHARACTER_WEIGHTS,
        "components": {
            agent_id: {
                "prediction_run_id": component.prediction_run_id,
                "raw_score": component.raw_score,
                "normalized_score": component.normalized_score,
                "rank": component.rank,
                "confidence": component.confidence,
            }
            for agent_id, component in sorted(row.components.items())
        },
    }


def build_reasons(row: SupervisorCharacterRunner) -> tuple[list[str], list[str]]:
    positives: list[str] = []
    negatives: list[str] = []
    rank1_agents = [agent_id for agent_id, component in row.components.items() if component.rank == 1]
    top3_agents = [agent_id for agent_id, component in row.components.items() if component.rank is not None and component.rank <= 3]
    if rank1_agents:
        positives.append("rank1_characters=" + ",".join(sorted(rank1_agents)))
    if top3_agents:
        positives.append("top3_characters=" + ",".join(sorted(top3_agents)))
    if row.available_character_count >= 4:
        positives.append(f"available_character_count={row.available_character_count}")
    if row.confidence < 0.5:
        negatives.append(f"low_supervisor_character_confidence={row.confidence:.2f}")
    missing = [agent_id for agent_id in DEFAULT_CHARACTER_WEIGHTS if agent_id not in row.components]
    if missing:
        negatives.append("missing_characters=" + ",".join(sorted(missing)))
    return positives, negatives


def build_evaluation_summary(row: SupervisorCharacterRunner) -> str:
    if row.raw_score is None:
        return "Character Agentの有効材料が少なく、統括評価は保留。"
    return (
        f"supervisor_character_rank={row.rank}, score={row.raw_score:.1f}, "
        f"confidence={row.confidence:.2f}, top3一致={row.agreement_top3_count}, "
        f"利用Character={row.available_character_count}"
    )


def build_summary(
    rows: list[SupervisorCharacterRunner],
    character_runs: list[CharacterRun],
    *,
    prediction_run_id: str | None,
    saved: bool,
) -> dict[str, Any]:
    mark_counts: dict[str, int] = {}
    for row in rows:
        mark_counts[row.mark or "(none)"] = mark_counts.get(row.mark or "(none)", 0) + 1
    return {
        "agent_id": AGENT_ID,
        "prediction_run_id": prediction_run_id,
        "saved": saved,
        "input_character_runs": [
            {"agent_id": run.agent_id, "prediction_run_id": run.prediction_run_id}
            for run in character_runs
        ],
        "race_count": len({row.race_id for row in rows}),
        "runner_count": len(rows),
        "mark_counts": dict(sorted(mark_counts.items())),
        "score_min": min((row.raw_score for row in rows if row.raw_score is not None), default=None),
        "score_max": max((row.raw_score for row in rows if row.raw_score is not None), default=None),
        "score_avg": round(sum(float(row.raw_score or 0.0) for row in rows if row.raw_score is not None) / len([row for row in rows if row.raw_score is not None]), 3)
        if any(row.raw_score is not None for row in rows)
        else None,
        "confidence_avg": round(sum(row.confidence for row in rows) / len(rows), 3) if rows else None,
        "sample_races": build_sample_races(rows),
    }


def build_sample_races(rows: list[SupervisorCharacterRunner]) -> list[dict[str, Any]]:
    by_race: dict[str, list[SupervisorCharacterRunner]] = {}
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
                        "rank": row.rank,
                        "score": row.raw_score,
                        "confidence": row.confidence,
                        "agreement_top3_count": row.agreement_top3_count,
                    }
                    for row in sorted(by_race[race_id], key=lambda item: (item.rank or 999, item.horse_no or 999))[:8]
                ],
            }
        )
    return samples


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


def to_float(value: object, default: float | None = None) -> float | None:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def to_int(value: object) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def build_prediction_run_id(race_ids: list[str] | None) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    suffix = "all" if not race_ids else "_".join(race_ids[:3])
    return f"supervisor_character_v0_1_0_{suffix}_{stamp}"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()
