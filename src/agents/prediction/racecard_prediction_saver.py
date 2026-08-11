from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from src.agents.prediction.racecard_specialist_preview import RacecardSpecialistPreview
from src.agents.prediction.schema import (
    AGENT_PREDICTIONS_DDL,
    AGENT_SCORES_DDL,
    PREDICTION_AGENTS_DDL,
    PREDICTION_INDEXES_DDL,
    PREDICTION_RUNS_DDL,
)
from src.common.sqlite_connection import sqlite_connection


PREDICTION_VERSION = "racecard_prediction_v0.1.0"
RUN_MODE = "racecard_formal_prediction"

AGENT_DEFINITIONS = {
    "index_agent_v0": {
        "name": "Index Agent v0",
        "type": "index",
        "version": "prediction_v0.1.0",
        "order": 1,
    },
    "pace_agent_v0": {
        "name": "Pace Agent v0",
        "type": "pace",
        "version": "pace_score_v0.1.2",
        "order": 2,
    },
    "condition_agent_v0": {
        "name": "Condition Agent v0",
        "type": "condition",
        "version": "condition_score_v0.1.0",
        "order": 3,
    },
    "pedigree_agent_v0": {
        "name": "Pedigree Agent v0",
        "type": "pedigree",
        "version": "pedigree_score_v0.1.1",
        "order": 4,
    },
    "workout_agent_v0": {
        "name": "Workout Agent v0",
        "type": "workout",
        "version": "workout_score_v0.1.1",
        "order": 5,
    },
}


class RacecardPredictionSaver:
    def __init__(self, racecard_db_path: str | Path, feature_db_path: str | Path) -> None:
        self._racecard_db_path = str(racecard_db_path)
        self._feature_db_path = str(feature_db_path)
        self._preview = RacecardSpecialistPreview(racecard_db_path, feature_db_path)

    def run_and_save(
        self,
        *,
        race_ids: list[str],
        prediction_run_id: str | None = None,
        snapshot_status: str = "active",
        index_feature_version: str = "feature_v0.1.0",
        workout_feature_version: str = "feature_v0.2.0",
        condition_feature_version: str = "feature_v0.3.0",
        pedigree_feature_version: str = "feature_v0.4.1",
        pace_feature_version: str = "feature_v0.5.2",
    ) -> dict[str, Any]:
        race_ids = sorted(set(race_ids))
        if not race_ids:
            raise ValueError("race_ids is required")

        prediction_run_id = prediction_run_id or build_racecard_prediction_run_id(race_ids)
        now = utc_now()
        self._ensure_prediction_schema(now)

        previews = [
            self._preview.run_preview(
                race_id=race_id,
                index_feature_version=index_feature_version,
                workout_feature_version=workout_feature_version,
                condition_feature_version=condition_feature_version,
                pedigree_feature_version=pedigree_feature_version,
                pace_feature_version=pace_feature_version,
                snapshot_status=snapshot_status,
            )
            for race_id in race_ids
        ]

        score_payloads: list[tuple[Any, ...]] = []
        prediction_payloads: list[tuple[Any, ...]] = []
        errors: list[dict[str, Any]] = []

        for preview in previews:
            if preview.get("error"):
                errors.append({"race_id": preview.get("race_id"), "error": preview["error"]})
                continue
            race_id = preview["race"]["race_id"]
            snapshot_id = preview.get("snapshot_id")
            market_data_available = bool(preview.get("market_data_available"))
            for agent_id, agent_payload in preview["agents"].items():
                agent_version = AGENT_DEFINITIONS.get(agent_id, {}).get("version", PREDICTION_VERSION)
                rows = agent_payload.get("all_runners", [])
                normalized = build_normalized_score_map(rows)
                for row in rows:
                    horse_id = row["horse_id"]
                    raw_score = coalesce_float(row.get("raw_score"), row.get("strength_score"))
                    rank = coalesce_int(row.get("rank"), row.get("strength_rank"))
                    confidence = coalesce_float(row.get("confidence"), row.get("feature_confidence"), 0.0)
                    normalized_score = normalized.get(horse_id)
                    mark = row.get("mark")
                    metadata = build_metadata(
                        row=row,
                        agent_id=agent_id,
                        snapshot_id=snapshot_id,
                        market_data_available=market_data_available,
                        normalized_score=normalized_score,
                    )
                    evaluation_summary = build_evaluation_summary(agent_id, raw_score, rank, confidence, row)
                    positive_reasons, negative_reasons = build_reasons(rank, confidence, row)
                    score_payloads.append(
                        (
                            prediction_run_id,
                            race_id,
                            horse_id,
                            agent_id,
                            raw_score,
                            normalized_score,
                            rank,
                            confidence,
                            agent_version,
                            agent_payload.get("feature_version"),
                            now,
                            now,
                        )
                    )
                    prediction_payloads.append(
                        (
                            prediction_run_id,
                            race_id,
                            horse_id,
                            agent_id,
                            mark,
                            rank,
                            evaluation_summary,
                            json.dumps(metadata, ensure_ascii=False, separators=(",", ":")),
                            json.dumps(positive_reasons, ensure_ascii=False),
                            json.dumps(negative_reasons, ensure_ascii=False),
                            1 if mark in {"\u25ce", "\u25cb", "\u25b2"} else 0,
                            1 if mark == "\u2606" else 0,
                            0,
                            confidence,
                            agent_version,
                            agent_payload.get("feature_version"),
                            now,
                            now,
                        )
                    )

        feature_versions = {
            "index": index_feature_version,
            "workout": workout_feature_version,
            "condition": condition_feature_version,
            "pedigree": pedigree_feature_version,
            "pace": pace_feature_version,
        }
        with sqlite_connection(self._feature_db_path) as connection:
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
                    race_ids[0] if len(race_ids) == 1 else None,
                    PREDICTION_VERSION,
                    json.dumps(feature_versions, ensure_ascii=False, sort_keys=True),
                    RUN_MODE,
                    "running",
                    now,
                    None,
                    json.dumps(errors, ensure_ascii=False) if errors else None,
                    now,
                    now,
                ],
            )
            connection.execute("DELETE FROM agent_scores WHERE prediction_run_id = ?", [prediction_run_id])
            connection.execute("DELETE FROM agent_predictions WHERE prediction_run_id = ?", [prediction_run_id])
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
                """
                UPDATE prediction_runs
                   SET status = ?, finished_at = ?, updated_at = ?
                 WHERE prediction_run_id = ?
                """,
                ["succeeded" if not errors else "failed", now, now, prediction_run_id],
            )
            connection.commit()

        return {
            "prediction_run_id": prediction_run_id,
            "prediction_version": PREDICTION_VERSION,
            "run_mode": RUN_MODE,
            "race_count": len(race_ids),
            "error_count": len(errors),
            "errors": errors,
            "agent_scores_count": len(score_payloads),
            "agent_predictions_count": len(prediction_payloads),
            "agent_counts": count_by_agent(prediction_payloads),
            "mark_counts": count_marks(prediction_payloads),
            "race_ids": race_ids,
        }

    def list_race_ids(
        self,
        *,
        start_date: str | None = None,
        end_date: str | None = None,
        race_ids: list[str] | None = None,
        snapshot_status: str = "active",
    ) -> list[str]:
        if race_ids:
            return sorted(set(race_ids))
        if not start_date or not end_date:
            raise ValueError("start_date/end_date or race_ids is required")
        with sqlite_connection(self._racecard_db_path) as connection:
            rows = connection.execute(
                """
                SELECT DISTINCT s.race_id
                  FROM racecard_snapshots s
                  INNER JOIN races r ON r.race_id = s.race_id
                 WHERE s.status = ?
                   AND r.date BETWEEN ? AND ?
                 ORDER BY s.race_id
                """,
                [snapshot_status, start_date, end_date],
            ).fetchall()
        return [row["race_id"] for row in rows]

    def _ensure_prediction_schema(self, now: str) -> None:
        with sqlite_connection(self._feature_db_path) as connection:
            connection.execute(PREDICTION_RUNS_DDL)
            connection.execute(PREDICTION_AGENTS_DDL)
            connection.execute(AGENT_SCORES_DDL)
            connection.execute(AGENT_PREDICTIONS_DDL)
            ensure_agent_predictions_metadata_column(connection)
            for ddl in PREDICTION_INDEXES_DDL:
                connection.execute(ddl)
            for agent_id, definition in AGENT_DEFINITIONS.items():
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
                        agent_id,
                        definition["name"],
                        definition["type"],
                        "Racecard formal prediction compatible specialist agent.",
                        1,
                        definition["order"],
                        now,
                        now,
                    ],
                )
            connection.commit()


def ensure_agent_predictions_metadata_column(connection: Any) -> None:
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(agent_predictions)").fetchall()}
    if "metadata_json" not in columns:
        connection.execute("ALTER TABLE agent_predictions ADD COLUMN metadata_json TEXT NULL")


def build_normalized_score_map(rows: list[dict[str, Any]]) -> dict[str, float | None]:
    scored = [
        (row["horse_id"], coalesce_float(row.get("raw_score"), row.get("strength_score")))
        for row in rows
        if coalesce_float(row.get("raw_score"), row.get("strength_score")) is not None
    ]
    if not scored:
        return {row["horse_id"]: None for row in rows}
    values = [score for _, score in scored if score is not None]
    min_score = min(values)
    max_score = max(values)
    if min_score == max_score:
        return {horse_id: 50.0 for horse_id, _ in scored}
    return {horse_id: round(((score - min_score) / (max_score - min_score)) * 100.0, 3) for horse_id, score in scored if score is not None}


def build_metadata(
    *,
    row: dict[str, Any],
    agent_id: str,
    snapshot_id: str | None,
    market_data_available: bool,
    normalized_score: float | None,
) -> dict[str, Any]:
    metadata = dict(row)
    metadata.update(
        {
            "source": "racecard_entries",
            "snapshot_id": snapshot_id,
            "agent_id": agent_id,
            "normalized_score": normalized_score,
            "market_data_available": market_data_available,
        }
    )
    return metadata


def build_evaluation_summary(
    agent_id: str,
    raw_score: float | None,
    rank: int | None,
    confidence: float | None,
    row: dict[str, Any],
) -> str:
    parts = [
        f"agent={agent_id}",
        f"rank={rank if rank is not None else 'unknown'}",
        f"score={format_float(raw_score)}",
        f"confidence={format_float(confidence)}",
    ]
    if row.get("value_score") is not None:
        parts.append(f"value={format_float(row.get('value_score'))}")
    if row.get("expected_pace_type") is not None:
        parts.append(f"expected_pace={row.get('expected_pace_type')}")
    if row.get("latest_course_type") is not None:
        parts.append(f"workout_course={row.get('latest_course_type')}")
    return ", ".join(parts)


def build_reasons(rank: int | None, confidence: float | None, row: dict[str, Any]) -> tuple[list[str], list[str]]:
    positives: list[str] = []
    negatives: list[str] = []
    if rank is not None and rank <= 3:
        positives.append(f"agent_rank={rank}")
    if confidence is not None and confidence >= 0.7:
        positives.append(f"confidence={confidence:.2f}")
    if confidence is None or confidence < 0.3:
        negatives.append("low_or_unknown_confidence")
    if rank is None:
        negatives.append("unknown_rank")
    if row.get("recent_n_runs") == 0:
        negatives.append("no_prior_time_index_runs")
    return positives, negatives


def count_by_agent(prediction_payloads: list[tuple[Any, ...]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for payload in prediction_payloads:
        agent_id = str(payload[3])
        counts[agent_id] = counts.get(agent_id, 0) + 1
    return dict(sorted(counts.items()))


def count_marks(prediction_payloads: list[tuple[Any, ...]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for payload in prediction_payloads:
        mark = str(payload[4] or "(none)")
        counts[mark] = counts.get(mark, 0) + 1
    return dict(sorted(counts.items()))


def build_racecard_prediction_run_id(race_ids: list[str]) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    if len(race_ids) == 1:
        return f"racecard_prediction_v0_1_0_{race_ids[0]}_{stamp}"
    first_date = race_ids[0][:8]
    last_date = race_ids[-1][:8]
    return f"racecard_prediction_v0_1_0_{first_date}_{last_date}_{stamp}"


def coalesce_float(*values: Any) -> float | None:
    for value in values:
        if value is None:
            continue
        try:
            return float(value)
        except (TypeError, ValueError):
            continue
    return None


def coalesce_int(*values: Any) -> int | None:
    for value in values:
        if value is None:
            continue
        try:
            return int(value)
        except (TypeError, ValueError):
            continue
    return None


def format_float(value: Any) -> str:
    parsed = coalesce_float(value)
    return "unknown" if parsed is None else f"{parsed:.3f}"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()
