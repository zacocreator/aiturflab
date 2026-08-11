from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agents.prediction.pedigree_agent_v0 import AGENT_ID, JRA_COURSE_NAMES
from src.common.sqlite_connection import sqlite_connection


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Summarize saved pedigree agent v0 run.")
    parser.add_argument("--db-path", default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db")
    parser.add_argument("--prediction-run-id", required=True)
    parser.add_argument("--jra-only", action="store_true")
    parser.add_argument("--json", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    with sqlite_connection(args.db_path) as conn:
        summary = summarize_pedigree_score_run(conn, args.prediction_run_id, args.jra_only)
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(render_summary(summary))


def summarize_pedigree_score_run(conn: sqlite3.Connection, prediction_run_id: str, jra_only: bool = False) -> dict[str, Any]:
    run_row = conn.execute(
        "SELECT prediction_run_id, prediction_version, feature_version, status, started_at, finished_at FROM prediction_runs WHERE prediction_run_id = ?",
        [prediction_run_id],
    ).fetchone()
    if run_row is None:
        raise SystemExit(f"prediction_run_id not found: {prediction_run_id}")

    filter_clause = ""
    params: list[Any] = [prediction_run_id, AGENT_ID]
    if jra_only:
        placeholders = ",".join(["?"] * len(JRA_COURSE_NAMES))
        filter_clause = f" AND r.course_name IN ({placeholders})"
        params.extend(sorted(JRA_COURSE_NAMES))

    rows = conn.execute(
        f"""
        SELECT
          s.race_id,
          s.horse_id,
          s.raw_score,
          s.normalized_score,
          s.rank,
          s.confidence,
          r.date,
          r.course_name,
          rs.finish_position,
          e.horse_no,
          f.sire_sample_count,
          f.bms_sample_count,
          f.similar_pedigree_runs
        FROM agent_scores s
        INNER JOIN races r ON r.race_id = s.race_id
        LEFT JOIN results rs ON rs.race_id = s.race_id AND rs.horse_id = s.horse_id
        LEFT JOIN entries e ON e.race_id = s.race_id AND e.horse_id = s.horse_id
        LEFT JOIN runner_feature_pedigree f
          ON f.race_id = s.race_id
         AND f.horse_id = s.horse_id
         AND f.feature_version = s.feature_version
        WHERE s.prediction_run_id = ?
          AND s.agent_id = ?
          {filter_clause}
        ORDER BY r.date, s.race_id, e.horse_no
        """,
        params,
    ).fetchall()

    payout_filter_clause = ""
    payout_params: list[Any] = [prediction_run_id, AGENT_ID]
    if jra_only:
        placeholders = ",".join(["?"] * len(JRA_COURSE_NAMES))
        payout_filter_clause = f" AND r.course_name IN ({placeholders})"
        payout_params.extend(sorted(JRA_COURSE_NAMES))
    payout_rows = conn.execute(
        f"""
        SELECT race_id, bet_type, selection_key, payout
        FROM payouts
        WHERE race_id IN (
          SELECT DISTINCT s.race_id
          FROM agent_scores s
          JOIN races r ON r.race_id = s.race_id
          WHERE prediction_run_id = ?
            AND agent_id = ?
            {payout_filter_clause}
        )
          AND bet_type IN ('WIN', 'PLACE')
        """,
        payout_params,
    ).fetchall()
    payout_map = {(row["race_id"], row["bet_type"], row["selection_key"]): int(row["payout"]) for row in payout_rows}

    horse_count = len(rows)
    race_count = len({row["race_id"] for row in rows})
    scored_rows = [row for row in rows if row["rank"] is not None]
    unknown_rows = [row for row in rows if row["rank"] is None]

    return {
        "prediction_run_id": prediction_run_id,
        "agent_id": AGENT_ID,
        "prediction_version": run_row["prediction_version"],
        "feature_version": run_row["feature_version"],
        "scope": "jra_only" if jra_only else "all",
        "status": run_row["status"],
        "started_at": run_row["started_at"],
        "finished_at": run_row["finished_at"],
        "race_count": race_count,
        "horse_count": horse_count,
        "scored_count": len(scored_rows),
        "unknown_count": len(unknown_rows),
        "unknown_rate": ratio(len(unknown_rows), horse_count),
        "raw_score_distribution": build_score_distribution([row["raw_score"] for row in scored_rows]),
        "normalized_score_distribution": build_score_distribution([row["normalized_score"] for row in scored_rows]),
        "confidence_distribution": build_distribution([round(float(row["confidence"] or 0.0), 1) for row in rows]),
        "sire_sample_count_distribution": build_distribution([int(row["sire_sample_count"] or 0) for row in rows]),
        "bms_sample_count_distribution": build_distribution([int(row["bms_sample_count"] or 0) for row in rows]),
        "pedigree_rank_1": build_roi_summary([row for row in scored_rows if row["rank"] == 1], payout_map),
        "pedigree_rank_top3": build_roi_summary([row for row in scored_rows if row["rank"] is not None and row["rank"] <= 3], payout_map),
        "confidence_band_results": build_confidence_band_results(rows, payout_map),
        "unknown_group_result": build_roi_summary(unknown_rows, payout_map),
    }


def build_confidence_band_results(rows: list[sqlite3.Row], payout_map: dict[tuple[str, str, str], int]) -> list[dict[str, Any]]:
    bands = [
        ("0.0", lambda value: value == 0.0),
        ("0.2", lambda value: value == 0.2),
        ("0.3", lambda value: value == 0.3),
        ("0.5", lambda value: value == 0.5),
        ("0.7-0.9", lambda value: value >= 0.7),
    ]
    result = []
    for label, predicate in bands:
        band_rows = [row for row in rows if predicate(round(float(row["confidence"] or 0.0), 1))]
        summary = build_roi_summary(band_rows, payout_map)
        summary["band"] = label
        result.append(summary)
    return result


def build_roi_summary(rows: list[sqlite3.Row], payout_map: dict[tuple[str, str, str], int]) -> dict[str, Any]:
    win_return = 0
    place_return = 0
    for row in rows:
        horse_no = row["horse_no"]
        if horse_no is None:
            continue
        horse_key = f"{int(horse_no):02d}"
        win_return += payout_map.get((row["race_id"], "WIN", horse_key), 0)
        place_return += payout_map.get((row["race_id"], "PLACE", horse_key), 0)
    return {
        "selections": len(rows),
        "win_rate": ratio(sum(1 for row in rows if to_int(row["finish_position"]) == 1), len(rows)),
        "place_rate": ratio(sum(1 for row in rows if is_place(to_int(row["finish_position"]))), len(rows)),
        "win_roi": roi(win_return, len(rows)),
        "place_roi": roi(place_return, len(rows)),
    }


def build_distribution(values: list[Any]) -> list[dict[str, Any]]:
    counts: dict[Any, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return [{"value": key, "count": counts[key]} for key in sorted(counts, key=lambda item: (str(type(item)), item))]


def build_score_distribution(values: list[float | None]) -> dict[str, float | None]:
    numeric_values = [float(value) for value in values if value is not None]
    if not numeric_values:
        return {"min": None, "max": None, "avg": None}
    return {"min": round(min(numeric_values), 4), "max": round(max(numeric_values), 4), "avg": round(sum(numeric_values) / len(numeric_values), 4)}


def ratio(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round(numerator / denominator, 4)


def roi(total_return: int, selections: int) -> float:
    if selections == 0:
        return 0.0
    return round(total_return / (selections * 100), 4)


def is_place(finish_position: int | None) -> bool:
    return finish_position is not None and finish_position <= 3


def to_int(value: object) -> int | None:
    return None if value is None else int(value)


def render_summary(summary: dict[str, Any]) -> str:
    lines = [
        f"prediction_run_id: {summary['prediction_run_id']}",
        f"agent_id: {summary['agent_id']}",
        f"prediction_version: {summary['prediction_version']}",
        f"feature_version: {summary['feature_version']}",
        f"scope: {summary['scope']}",
        f"status: {summary['status']}",
        f"race_count: {summary['race_count']}",
        f"horse_count: {summary['horse_count']}",
        f"scored_count: {summary['scored_count']}",
        f"unknown_count: {summary['unknown_count']}",
        f"unknown_rate: {summary['unknown_rate']}",
        f"raw_score_distribution: {summary['raw_score_distribution']}",
        f"normalized_score_distribution: {summary['normalized_score_distribution']}",
        f"confidence_distribution: {summary['confidence_distribution']}",
        f"sire_sample_count_distribution: {summary['sire_sample_count_distribution'][:10]}",
        f"bms_sample_count_distribution: {summary['bms_sample_count_distribution'][:10]}",
        f"pedigree_rank_1: {summary['pedigree_rank_1']}",
        f"pedigree_rank_top3: {summary['pedigree_rank_top3']}",
        "confidence_band_results:",
    ]
    for row in summary["confidence_band_results"]:
        lines.append(f"  {row['band']}: {row}")
    lines.append(f"unknown_group_result: {summary['unknown_group_result']}")
    return "\n".join(lines)


if __name__ == "__main__":
    main()
