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


AGENT_ID = "workout_agent_v0"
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Summarize saved workout score v0 run.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path",
    )
    parser.add_argument("--prediction-run-id", required=True)
    scope_group = parser.add_mutually_exclusive_group()
    scope_group.add_argument("--jra-only", action="store_true", help="Restrict summary to JRA races only.")
    scope_group.add_argument("--include-local", action="store_true", help="Include local/non-JRA races (default).")
    parser.add_argument("--json", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    conn = sqlite3.connect(args.db_path)
    conn.row_factory = sqlite3.Row
    try:
        summary = summarize_workout_score_run(
            conn,
            args.prediction_run_id,
            jra_only=args.jra_only,
        )
        if args.json:
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        else:
            print(render_summary(summary))
    finally:
        conn.close()


def summarize_workout_score_run(
    conn: sqlite3.Connection,
    prediction_run_id: str,
    jra_only: bool = False,
) -> dict[str, Any]:
    run_row = conn.execute(
        """
        SELECT prediction_run_id, prediction_version, feature_version, status, started_at, finished_at
        FROM prediction_runs
        WHERE prediction_run_id = ?
        """,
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

    base_rows = conn.execute(
        f"""
        SELECT
          s.race_id,
          s.horse_id,
          s.raw_score,
          s.normalized_score,
          s.rank,
          s.confidence,
          s.feature_version,
          r.date,
          rs.finish_position,
          e.horse_no,
          f.latest_course_type,
          f.latest_distance,
          f.workout_count_14d,
          f.workout_count_30d
        FROM agent_scores s
        INNER JOIN races r
          ON r.race_id = s.race_id
        LEFT JOIN results rs
          ON rs.race_id = s.race_id
         AND rs.horse_id = s.horse_id
        LEFT JOIN entries e
          ON e.race_id = s.race_id
         AND e.horse_id = s.horse_id
        LEFT JOIN runner_feature_workout f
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

    payout_params: list[Any] = [prediction_run_id, AGENT_ID]
    payout_filter_clause = ""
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
          JOIN races r
            ON r.race_id = s.race_id
          WHERE prediction_run_id = ?
            AND agent_id = ?
            {payout_filter_clause}
        )
          AND bet_type IN ('WIN', 'PLACE')
        """,
        payout_params,
    ).fetchall()
    payout_map = {
        (row["race_id"], row["bet_type"], row["selection_key"]): int(row["payout"])
        for row in payout_rows
    }

    horse_count = len(base_rows)
    race_count = len({row["race_id"] for row in base_rows})
    scored_rows = [row for row in base_rows if row["raw_score"] is not None]
    unknown_rows = [row for row in base_rows if row["raw_score"] is None or float(row["confidence"] or 0.0) == 0.0]

    rank_1_rows = [row for row in base_rows if row["rank"] == 1]
    rank_top3_rows = [row for row in base_rows if row["rank"] is not None and int(row["rank"]) <= 3]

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
        "normalized_score_distribution": build_score_distribution(
            [row["normalized_score"] for row in scored_rows]
        ),
        "confidence_distribution": build_distribution(
            [round(float(row["confidence"] or 0.0), 1) for row in base_rows]
        ),
        "course_type_counts": build_distribution(
            [(row["latest_course_type"] or "UNKNOWN") for row in base_rows]
        ),
        "latest_distance_counts": build_distribution(
            [str(row["latest_distance"]) for row in base_rows if row["latest_distance"] is not None]
        ),
        "yearly_coverage": build_period_coverage(base_rows, period="year"),
        "monthly_coverage": build_monthly_coverage(base_rows),
        "workout_rank_1": build_roi_summary(rank_1_rows, payout_map),
        "workout_rank_top3": build_roi_summary(rank_top3_rows, payout_map),
        "confidence_band_results": build_confidence_band_results(base_rows, payout_map),
        "unknown_group_result": build_roi_summary(unknown_rows, payout_map),
    }


def build_roi_summary(rows: list[sqlite3.Row], payout_map: dict[tuple[str, str, str], int]) -> dict[str, Any]:
    win_return = 0
    place_return = 0
    for row in rows:
        horse_key = f"{int(row['horse_no']):02d}"
        win_return += payout_map.get((row["race_id"], "WIN", horse_key), 0)
        place_return += payout_map.get((row["race_id"], "PLACE", horse_key), 0)
    return {
        "selections": len(rows),
        "win_rate": ratio(sum(1 for row in rows if row["finish_position"] == 1), len(rows)),
        "place_rate": ratio(
            sum(1 for row in rows if row["finish_position"] is not None and int(row["finish_position"]) <= 3),
            len(rows),
        ),
        "win_roi": roi(win_return, len(rows)),
        "place_roi": roi(place_return, len(rows)),
    }


def build_confidence_band_results(
    rows: list[sqlite3.Row],
    payout_map: dict[tuple[str, str, str], int],
) -> list[dict[str, Any]]:
    bands = [
        ("0.0", lambda value: value == 0.0),
        ("0.1-0.4", lambda value: 0.0 < value < 0.5),
        ("0.5", lambda value: value == 0.5),
        ("0.7", lambda value: value == 0.7),
        ("0.8-0.9", lambda value: 0.8 <= value <= 0.9),
    ]
    result: list[dict[str, Any]] = []
    for label, matcher in bands:
        band_rows = [row for row in rows if matcher(round(float(row["confidence"] or 0.0), 1))]
        summary = build_roi_summary(band_rows, payout_map)
        summary["band"] = label
        result.append(summary)
    return result


def build_monthly_coverage(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    return build_period_coverage(rows, period="month")


def build_period_coverage(rows: list[sqlite3.Row], period: str) -> list[dict[str, Any]]:
    month_groups: dict[str, list[sqlite3.Row]] = {}
    for row in rows:
        date_value = str(row["date"])
        period_key = date_value[:4] if period == "year" else date_value[:7]
        month_groups.setdefault(period_key, []).append(row)

    result: list[dict[str, Any]] = []
    for period_key in sorted(month_groups):
        period_rows = month_groups[period_key]
        scored_rows = [row for row in period_rows if row["raw_score"] is not None]
        unknown_rows = [
            row
            for row in period_rows
            if row["raw_score"] is None or round(float(row["confidence"] or 0.0), 1) == 0.0
        ]
        result.append(
            {
                period: period_key,
                "race_count": len({row["race_id"] for row in period_rows}),
                "runner_count": len(period_rows),
                "scored_runner_count": len(scored_rows),
                "unknown_count": len(unknown_rows),
                "coverage_rate": ratio(len(scored_rows), len(period_rows)),
                "unknown_rate": ratio(len(unknown_rows), len(period_rows)),
                "confidence_distribution": build_distribution(
                    [round(float(row["confidence"] or 0.0), 1) for row in period_rows]
                ),
            }
        )
    return result


def build_distribution(values: list[Any]) -> list[dict[str, Any]]:
    counts: dict[Any, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return [
        {"value": key, "count": counts[key]}
        for key in sorted(counts, key=lambda item: (str(type(item)), item))
    ]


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


def roi(total_return: int, selections: int) -> float:
    if selections == 0:
        return 0.0
    return round(total_return / (selections * 100), 4)


def render_summary(summary: dict[str, Any]) -> str:
    lines = [
        f"prediction_run_id: {summary['prediction_run_id']}",
        f"agent_id: {summary['agent_id']}",
        f"prediction_version: {summary['prediction_version']}",
        f"feature_version: {summary['feature_version']}",
        f"status: {summary['status']}",
        f"race_count: {summary['race_count']}",
        f"horse_count: {summary['horse_count']}",
        f"scored_count: {summary['scored_count']}",
        f"unknown_count: {summary['unknown_count']}",
        f"unknown_rate: {summary['unknown_rate']}",
        f"raw_score_distribution: {summary['raw_score_distribution']}",
        f"normalized_score_distribution: {summary['normalized_score_distribution']}",
        f"workout_rank_1: {summary['workout_rank_1']}",
        f"workout_rank_top3: {summary['workout_rank_top3']}",
        f"unknown_group_result: {summary['unknown_group_result']}",
        "",
        "confidence_distribution:",
    ]
    for row in summary["confidence_distribution"]:
        lines.append(f"  {row['value']}: {row['count']}")
    lines.append("")
    lines.append("course_type_counts:")
    for row in summary["course_type_counts"]:
        lines.append(f"  {row['value']}: {row['count']}")
    lines.append("")
    lines.append("latest_distance_counts:")
    for row in summary["latest_distance_counts"]:
        lines.append(f"  {row['value']}F: {row['count']}")
    lines.append("")
    lines.append("yearly_coverage:")
    for row in summary["yearly_coverage"]:
        lines.append(
            "  "
            + f"{row['year']}: races={row['race_count']} runners={row['runner_count']} "
            + f"scored={row['scored_runner_count']} unknown={row['unknown_count']} "
            + f"coverage={row['coverage_rate']} unknown_rate={row['unknown_rate']} "
            + f"conf={render_confidence_distribution_inline(row['confidence_distribution'])}"
        )
    lines.append("")
    lines.append("monthly_coverage:")
    for row in summary["monthly_coverage"]:
        lines.append(
            "  "
            + f"{row['month']}: races={row['race_count']} runners={row['runner_count']} "
            + f"scored={row['scored_runner_count']} unknown={row['unknown_count']} "
            + f"coverage={row['coverage_rate']} unknown_rate={row['unknown_rate']} "
            + f"conf={render_confidence_distribution_inline(row['confidence_distribution'])}"
        )
    lines.append("")
    lines.append("confidence_band_results:")
    for row in summary["confidence_band_results"]:
        lines.append(
            "  "
            + f"{row['band']}: selections={row['selections']} "
            + f"win_rate={row['win_rate']} place_rate={row['place_rate']} "
            + f"win_roi={row['win_roi']} place_roi={row['place_roi']}"
        )
    return "\n".join(lines)


def render_confidence_distribution_inline(rows: list[dict[str, Any]]) -> str:
    return ", ".join(f"{row['value']}={row['count']}" for row in rows)


if __name__ == "__main__":
    main()
