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


AGENT_ID = "supervisor_agent_v0"
AGENT_NAME = "Supervisor Agent v0"
PREDICTION_VERSION = "supervisor_prediction_v0.1.1"
DEFAULT_FEATURE_VERSION = "supervisor_input_v0.1.1"
DEFAULT_AGENT_WEIGHTS = {
    "index_agent_v0": 0.35,
    "condition_agent_v0": 0.30,
    "pace_agent_v0": 0.12,
    "pedigree_agent_v0": 0.12,
    "workout_agent_v0": 0.11,
}
JRA_COURSE_NAMES = {
    "Sapporo",
    "Hakodate",
    "Fukushima",
    "Niigata",
    "Tokyo",
    "Nakayama",
    "Chukyo",
    "Kyoto",
    "Hanshin",
    "Kokura",
}


@dataclass(frozen=True)
class AgentRun:
    agent_id: str
    prediction_run_id: str


@dataclass
class ComponentScore:
    agent_id: str
    prediction_run_id: str
    normalized_score: float | None
    raw_score: float | None
    rank: int | None
    confidence: float
    score_version: str | None
    feature_version: str | None
    prediction_confidence: float = 0.0
    score_gap_to_next: float | None = None
    score_gap_to_prev: float | None = None


@dataclass
class SupervisorRunnerScore:
    race_id: str
    race_date: str
    course_name: str | None
    race_no: int | None
    race_name: str | None
    horse_id: str
    horse_name: str | None
    horse_no: int | None
    finish_position: int | None
    popularity: int | None
    win_odds: float | None
    components: dict[str, ComponentScore]
    raw_score: float | None
    normalized_score: float | None
    rank: int | None
    confidence: float
    agreement_rank1_count: int
    agreement_top3_count: int
    available_agent_count: int
    mark: str | None = None


class SupervisorAgentV0:
    def __init__(self, db_path: str | Path) -> None:
        self._db_path = db_path

    def run_preview(
        self,
        *,
        agent_runs: list[AgentRun],
        start_date: str | None,
        end_date: str | None,
        race_ids: list[str],
        jra_only: bool,
    ) -> dict[str, Any]:
        rows = self._build_scores(
            agent_runs=agent_runs,
            start_date=start_date,
            end_date=end_date,
            race_ids=race_ids,
            jra_only=jra_only,
        )
        return build_preview_summary(rows, agent_runs, start_date=start_date, end_date=end_date, jra_only=jra_only)

    def run_and_save(
        self,
        *,
        agent_runs: list[AgentRun],
        start_date: str | None,
        end_date: str | None,
        race_ids: list[str],
        jra_only: bool,
        prediction_run_id: str | None,
        feature_version: str,
    ) -> dict[str, Any]:
        self.ensure_prediction_schema()
        rows = self._build_scores(
            agent_runs=agent_runs,
            start_date=start_date,
            end_date=end_date,
            race_ids=race_ids,
            jra_only=jra_only,
        )
        prediction_run_id = prediction_run_id or build_prediction_run_id(start_date, end_date, race_ids)
        now = utc_now()
        race_id_value = race_ids[0] if len(race_ids) == 1 else None

        score_payloads: list[tuple[Any, ...]] = []
        prediction_payloads: list[tuple[Any, ...]] = []
        for row in rows:
            metadata = build_metadata(row, agent_runs)
            positive_reasons, negative_reasons = build_reasons(row)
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
                    PREDICTION_VERSION,
                    feature_version,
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
                    json.dumps(metadata, ensure_ascii=False),
                    json.dumps(positive_reasons, ensure_ascii=False),
                    json.dumps(negative_reasons, ensure_ascii=False),
                    1 if row.mark in {"\u25ce", "\u25cb", "\u25b2"} else 0,
                    1 if row.mark == "\u2606" else 0,
                    0,
                    row.confidence,
                    PREDICTION_VERSION,
                    feature_version,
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
                    feature_version,
                    "manual_supervisor_score",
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

        summary = build_preview_summary(rows, agent_runs, start_date=start_date, end_date=end_date, jra_only=jra_only)
        summary["prediction_run_id"] = prediction_run_id
        summary["saved"] = {
            "agent_scores_count": len(score_payloads),
            "agent_predictions_count": len(prediction_payloads),
            "mark_counts": build_mark_counts(rows),
        }
        return summary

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
                    "supervisor",
                    "Combines saved specialist agent scores without recalculating specialist features.",
                    1,
                    90,
                    now,
                    now,
                ],
            )
            connection.commit()

    def _build_scores(
        self,
        *,
        agent_runs: list[AgentRun],
        start_date: str | None,
        end_date: str | None,
        race_ids: list[str],
        jra_only: bool,
    ) -> list[SupervisorRunnerScore]:
        with sqlite_connection(self._db_path) as connection:
            component_rows = load_component_rows(
                connection,
                agent_runs=agent_runs,
                start_date=start_date,
                end_date=end_date,
                race_ids=race_ids,
                jra_only=jra_only,
            )

        scores_by_runner: dict[tuple[str, str], SupervisorRunnerScore] = {}
        for item in component_rows:
            key = (item["race_id"], item["horse_id"])
            if key not in scores_by_runner:
                scores_by_runner[key] = SupervisorRunnerScore(
                    race_id=item["race_id"],
                    race_date=item["date"],
                    course_name=item["course_name"],
                    race_no=to_int(item["race_no"]),
                    race_name=item["race_name"],
                    horse_id=item["horse_id"],
                    horse_name=item["horse_name"],
                    horse_no=to_int(item["horse_no"]),
                    finish_position=to_int(item["finish_position"]),
                    popularity=to_int(item["popularity"]),
                    win_odds=to_float(item["win_odds"]),
                    components={},
                    raw_score=None,
                    normalized_score=None,
                    rank=None,
                    confidence=0.0,
                    agreement_rank1_count=0,
                    agreement_top3_count=0,
                    available_agent_count=0,
                )
            scores_by_runner[key].components[item["agent_id"]] = ComponentScore(
                agent_id=item["agent_id"],
                prediction_run_id=item["prediction_run_id"],
                normalized_score=to_float(item["normalized_score"]),
                raw_score=to_float(item["raw_score"]),
                rank=to_int(item["rank"]),
                confidence=to_float(item["confidence"]) or 0.0,
                score_version=item["score_version"],
                feature_version=item["feature_version"],
            )

        rows = list(scores_by_runner.values())
        enrich_component_prediction_confidence(rows)
        for row in rows:
            compute_supervisor_score(row)

        rank_by_race(rows)
        return sorted(rows, key=lambda item: (item.race_date, item.race_id, item.rank or 999, item.horse_no or 999))


def load_component_rows(
    connection: Any,
    *,
    agent_runs: list[AgentRun],
    start_date: str | None,
    end_date: str | None,
    race_ids: list[str],
    jra_only: bool,
) -> list[Any]:
    run_pairs = [(run.agent_id, run.prediction_run_id) for run in agent_runs]
    pair_clause = " OR ".join(["(s.agent_id = ? AND s.prediction_run_id = ?)"] * len(run_pairs))
    params: list[Any] = []
    for agent_id, prediction_run_id in run_pairs:
        params.extend([agent_id, prediction_run_id])

    where_clauses = [f"({pair_clause})"]
    if race_ids:
        placeholders = ",".join(["?"] * len(race_ids))
        where_clauses.append(f"s.race_id IN ({placeholders})")
        params.extend(race_ids)
    else:
        if start_date is not None:
            where_clauses.append("r.date >= ?")
            params.append(start_date)
        if end_date is not None:
            where_clauses.append("r.date <= ?")
            params.append(end_date)
    if jra_only:
        placeholders = ",".join(["?"] * len(JRA_COURSE_NAMES))
        where_clauses.append(f"r.course_name IN ({placeholders})")
        params.extend(sorted(JRA_COURSE_NAMES))

    return connection.execute(
        f"""
        SELECT
          s.prediction_run_id,
          s.agent_id,
          s.race_id,
          s.horse_id,
          s.raw_score,
          s.normalized_score,
          s.rank,
          s.confidence,
          s.score_version,
          s.feature_version,
          r.date,
          r.course_name,
          r.race_no,
          r.race_name,
          rs.finish_position,
          rs.popularity,
          rs.win_odds,
          e.horse_no,
          h.horse_name
        FROM agent_scores s
        INNER JOIN races r
          ON r.race_id = s.race_id
        LEFT JOIN results rs
          ON rs.race_id = s.race_id
         AND rs.horse_id = s.horse_id
        LEFT JOIN entries e
          ON e.race_id = s.race_id
         AND e.horse_id = s.horse_id
        LEFT JOIN horses h
          ON h.horse_id = s.horse_id
        WHERE {" AND ".join(where_clauses)}
        """,
        params,
    ).fetchall()


def compute_supervisor_score(row: SupervisorRunnerScore) -> None:
    weighted_total = 0.0
    effective_weight_total = 0.0
    configured_weight_total = sum(DEFAULT_AGENT_WEIGHTS.values())
    rank1_count = 0
    top3_count = 0
    available_count = 0
    for agent_id, base_weight in DEFAULT_AGENT_WEIGHTS.items():
        component = row.components.get(agent_id)
        if component is None:
            continue
        if component.normalized_score is None or component.rank is None or component.confidence <= 0.0:
            continue
        evidence_confidence = clamp(component.confidence, 0.0, 1.0)
        prediction_confidence = clamp(component.prediction_confidence, 0.0, 1.0)
        effective_weight = base_weight * evidence_confidence * prediction_confidence
        if effective_weight <= 0.0:
            continue
        weighted_total += component.normalized_score * effective_weight
        effective_weight_total += effective_weight
        available_count += 1
        if component.rank == 1:
            rank1_count += 1
        if component.rank <= 3:
            top3_count += 1

    row.available_agent_count = available_count
    row.agreement_rank1_count = rank1_count
    row.agreement_top3_count = top3_count
    if effective_weight_total <= 0.0:
        row.raw_score = None
        row.confidence = 0.0
        return

    base_score = weighted_total / effective_weight_total
    agreement_bonus = min(8.0, (rank1_count * 2.5) + (top3_count * 1.0))
    row.raw_score = round(clamp(base_score + agreement_bonus, 0.0, 100.0), 3)
    coverage_confidence = effective_weight_total / configured_weight_total
    agreement_confidence = min(0.12, (rank1_count * 0.035) + (top3_count * 0.015))
    row.confidence = round(clamp(coverage_confidence + agreement_confidence, 0.0, 1.0), 3)


def enrich_component_prediction_confidence(rows: list[SupervisorRunnerScore]) -> None:
    by_race_agent: dict[tuple[str, str], list[ComponentScore]] = {}
    for row in rows:
        for agent_id, component in row.components.items():
            by_race_agent.setdefault((row.race_id, agent_id), []).append(component)

    for components in by_race_agent.values():
        ranked = [
            component
            for component in components
            if component.rank is not None and component.normalized_score is not None and component.confidence > 0.0
        ]
        ranked.sort(key=lambda component: (component.rank or 999, -float(component.normalized_score or 0.0)))
        for index, component in enumerate(ranked):
            current_score = float(component.normalized_score or 0.0)
            prev_score = float(ranked[index - 1].normalized_score or 0.0) if index > 0 else None
            next_score = float(ranked[index + 1].normalized_score or 0.0) if index + 1 < len(ranked) else None
            component.score_gap_to_prev = None if prev_score is None else round(prev_score - current_score, 3)
            component.score_gap_to_next = None if next_score is None else round(current_score - next_score, 3)
            component.prediction_confidence = compute_component_prediction_confidence(component)


def compute_component_prediction_confidence(component: ComponentScore) -> float:
    if component.rank is None or component.normalized_score is None or component.confidence <= 0.0:
        return 0.0

    if component.rank == 1:
        value = 0.75
    elif component.rank <= 3:
        value = 0.60
    elif component.rank <= 5:
        value = 0.40
    else:
        value = 0.20

    normalized_score = float(component.normalized_score)
    if normalized_score >= 80.0:
        value += 0.10
    elif normalized_score >= 70.0:
        value += 0.05
    elif normalized_score < 40.0:
        value -= 0.05

    if component.score_gap_to_next is not None:
        if component.score_gap_to_next >= 15.0:
            value += 0.10
        elif component.score_gap_to_next >= 8.0:
            value += 0.05

    if component.rank > 1 and component.score_gap_to_prev is not None and component.score_gap_to_prev <= 3.0:
        value -= 0.05

    if component.confidence < 0.3:
        value = min(value, 0.4)

    return round(clamp(value, 0.0, 1.0), 3)


def rank_by_race(rows: list[SupervisorRunnerScore]) -> None:
    by_race: dict[str, list[SupervisorRunnerScore]] = {}
    for row in rows:
        by_race.setdefault(row.race_id, []).append(row)
    for race_rows in by_race.values():
        scored = [row for row in race_rows if row.raw_score is not None]
        scored.sort(key=lambda row: (-float(row.raw_score or 0.0), -(row.confidence), row.horse_no or 999))
        raw_values = [float(row.raw_score or 0.0) for row in scored]
        min_score = min(raw_values) if raw_values else None
        max_score = max(raw_values) if raw_values else None
        for index, row in enumerate(scored, start=1):
            row.rank = index
            if min_score is None or max_score is None or max_score == min_score:
                row.normalized_score = 50.0
            else:
                row.normalized_score = round(((float(row.raw_score or 0.0) - min_score) / (max_score - min_score)) * 100.0, 3)
            row.mark = build_rank_mark(row.rank, row.confidence, star=True)


def build_preview_summary(
    rows: list[SupervisorRunnerScore],
    agent_runs: list[AgentRun],
    *,
    start_date: str | None,
    end_date: str | None,
    jra_only: bool,
) -> dict[str, Any]:
    rank1 = [row for row in rows if row.rank == 1]
    rank_top3 = [row for row in rows if row.rank is not None and row.rank <= 3]
    unknown = [row for row in rows if row.raw_score is None or round(row.confidence, 1) == 0.0]
    return {
        "agent_id": AGENT_ID,
        "prediction_version": PREDICTION_VERSION,
        "start_date": start_date,
        "end_date": end_date,
        "scope": "jra_only" if jra_only else "all",
        "input_agent_runs": [
            {"agent_id": run.agent_id, "prediction_run_id": run.prediction_run_id}
            for run in agent_runs
        ],
        "race_count": len({row.race_id for row in rows}),
        "runner_count": len(rows),
        "scored_count": len([row for row in rows if row.raw_score is not None]),
        "unknown_count": len(unknown),
        "unknown_rate": ratio(len(unknown), len(rows)),
        "raw_score_distribution": build_score_distribution([row.raw_score for row in rows]),
        "normalized_score_distribution": build_score_distribution([row.normalized_score for row in rows]),
        "confidence_distribution": build_distribution([round(row.confidence, 1) for row in rows]),
        "component_prediction_confidence_distribution": build_distribution(
            [
                round(component.prediction_confidence, 1)
                for row in rows
                for component in row.components.values()
                if component.prediction_confidence > 0.0
            ]
        ),
        "available_agent_count_distribution": build_distribution([row.available_agent_count for row in rows]),
        "agreement_top3_count_distribution": build_distribution([row.agreement_top3_count for row in rows]),
        "rank_1": build_result_summary(rank1),
        "rank_top3": build_result_summary(rank_top3),
        "unknown_group": build_result_summary(unknown),
        "mark_counts": build_mark_counts(rows),
        "sample_races": build_sample_races(rows),
    }


def build_result_summary(rows: list[SupervisorRunnerScore]) -> dict[str, Any]:
    finished = [row for row in rows if row.finish_position is not None]
    return {
        "selections": len(rows),
        "win_count": sum(1 for row in finished if row.finish_position == 1),
        "place_count": sum(1 for row in finished if row.finish_position is not None and row.finish_position <= 3),
        "win_rate": ratio(sum(1 for row in finished if row.finish_position == 1), len(rows)),
        "place_rate": ratio(sum(1 for row in finished if row.finish_position is not None and row.finish_position <= 3), len(rows)),
        "avg_finish_position": round(sum(row.finish_position or 0 for row in finished) / len(finished), 4) if finished else None,
    }


def build_mark_counts(rows: list[SupervisorRunnerScore]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        key = row.mark or "none"
        counts[key] = counts.get(key, 0) + 1
    return dict(sorted(counts.items()))


def build_sample_races(rows: list[SupervisorRunnerScore]) -> list[dict[str, Any]]:
    by_race: dict[str, list[SupervisorRunnerScore]] = {}
    for row in rows:
        by_race.setdefault(row.race_id, []).append(row)
    samples: list[dict[str, Any]] = []
    for race_id in sorted(by_race)[:5]:
        race_rows = sorted(by_race[race_id], key=lambda item: (item.rank or 999, item.horse_no or 999))
        first = race_rows[0]
        samples.append(
            {
                "race_id": race_id,
                "date": first.race_date,
                "course_name": first.course_name,
                "race_no": first.race_no,
                "race_name": first.race_name,
                "runners": [
                    {
                        "horse_no": row.horse_no,
                        "horse_name": row.horse_name,
                        "mark": row.mark,
                        "rank": row.rank,
                        "raw_score": row.raw_score,
                        "confidence": row.confidence,
                        "agreement_top3_count": row.agreement_top3_count,
                        "available_agent_count": row.available_agent_count,
                        "finish_position": row.finish_position,
                    }
                    for row in race_rows
                    if row.mark is not None
                ],
            }
        )
    return samples


def build_metadata(row: SupervisorRunnerScore, agent_runs: list[AgentRun]) -> dict[str, Any]:
    return {
        "strength_score": row.raw_score,
        "strength_rank": row.rank,
        "normalized_score": row.normalized_score,
        "value_score": None,
        "value_rank": None,
        "feature_confidence": row.confidence,
        "supervisor_score": row.raw_score,
        "supervisor_rank": row.rank,
        "supervisor_confidence": row.confidence,
        "available_agent_count": row.available_agent_count,
        "agreement_rank1_count": row.agreement_rank1_count,
        "agreement_top3_count": row.agreement_top3_count,
        "input_agent_runs": {
            run.agent_id: run.prediction_run_id
            for run in agent_runs
        },
        "components": {
            agent_id: {
                "prediction_run_id": component.prediction_run_id,
                "raw_score": component.raw_score,
                "normalized_score": component.normalized_score,
                "rank": component.rank,
                "evidence_confidence": component.confidence,
                "prediction_confidence": component.prediction_confidence,
                "score_gap_to_next": component.score_gap_to_next,
                "score_gap_to_prev": component.score_gap_to_prev,
                "score_version": component.score_version,
                "feature_version": component.feature_version,
            }
            for agent_id, component in sorted(row.components.items())
        },
    }


def build_reasons(row: SupervisorRunnerScore) -> tuple[list[str], list[str]]:
    positives: list[str] = []
    negatives: list[str] = []
    top3_agents = [agent_id for agent_id, component in row.components.items() if component.rank is not None and component.rank <= 3]
    rank1_agents = [agent_id for agent_id, component in row.components.items() if component.rank == 1]
    if rank1_agents:
        positives.append("rank1_agents=" + ",".join(sorted(rank1_agents)))
    if top3_agents:
        positives.append("top3_agents=" + ",".join(sorted(top3_agents)))
    if row.available_agent_count >= 4:
        positives.append(f"available_agent_count={row.available_agent_count}")
    if row.confidence < 0.5:
        negatives.append(f"low_supervisor_confidence={row.confidence:.2f}")
    missing_agents = [agent_id for agent_id in DEFAULT_AGENT_WEIGHTS if agent_id not in row.components]
    if missing_agents:
        negatives.append("missing_agents=" + ",".join(sorted(missing_agents)))
    return positives, negatives


def build_evaluation_summary(row: SupervisorRunnerScore) -> str:
    if row.raw_score is None:
        return "専門Agentの有効材料が少なく、統括評価は保留。"
    return (
        f"統括rank={row.rank}, score={row.raw_score:.1f}, "
        f"confidence={row.confidence:.2f}, top3一致={row.agreement_top3_count}, "
        f"利用Agent={row.available_agent_count}。"
    )


def ensure_agent_predictions_metadata_column(connection: Any) -> None:
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(agent_predictions)").fetchall()}
    if "metadata_json" not in columns:
        connection.execute("ALTER TABLE agent_predictions ADD COLUMN metadata_json TEXT NULL")


def build_prediction_run_id(start_date: str | None, end_date: str | None, race_ids: list[str]) -> str:
    now = datetime.now().strftime("%Y%m%d%H%M%S")
    if race_ids:
        suffix = "race_" + "_".join(race_ids[:3])
    else:
        suffix = f"{start_date or 'all'}_{end_date or 'all'}".replace("-", "")
    return f"supervisor_v0_1_0_{suffix}_{now}"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_distribution(values: list[Any]) -> list[dict[str, Any]]:
    counts: dict[str, int] = {}
    for value in values:
        key = str(value)
        counts[key] = counts.get(key, 0) + 1
    return [{"value": key, "count": counts[key]} for key in sorted(counts)]


def build_score_distribution(values: list[float | None]) -> dict[str, float | None]:
    numeric_values = [float(value) for value in values if value is not None]
    if not numeric_values:
        return {"min": None, "max": None, "avg": None}
    return {
        "min": round(min(numeric_values), 4),
        "max": round(max(numeric_values), 4),
        "avg": round(sum(numeric_values) / len(numeric_values), 4),
    }


def ratio(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round(numerator / denominator, 4)


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def to_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def to_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
