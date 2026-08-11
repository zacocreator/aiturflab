from __future__ import annotations

import argparse
import json
import sqlite3
from dataclasses import dataclass
from typing import Any


DEFAULT_DB_PATH = r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db"
DEFAULT_AGENTS = [
    "index_agent_v0",
    "pace_agent_v0",
    "condition_agent_v0",
    "pedigree_agent_v0",
    "workout_agent_v0",
]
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Compare saved agent_scores across multiple specialist agents."
    )
    parser.add_argument("--db-path", default=DEFAULT_DB_PATH)
    parser.add_argument("--start-date", default=None)
    parser.add_argument("--end-date", default=None)
    parser.add_argument(
        "--agent-run",
        action="append",
        default=[],
        help="Explicit agent run in AGENT_ID=PREDICTION_RUN_ID format. Can be repeated.",
    )
    parser.add_argument(
        "--agent",
        action="append",
        default=[],
        help="Agent id to compare using its latest saved prediction_run_id. Can be repeated.",
    )
    parser.add_argument(
        "--default-agents",
        action="store_true",
        help="Use latest runs for the default specialist agents.",
    )
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--jra-only", action="store_true")
    scope.add_argument("--include-local", action="store_true")
    parser.add_argument("--top-n", type=int, default=3)
    parser.add_argument(
        "--min-race-count",
        type=int,
        default=100,
        help="Minimum distinct race count when auto-selecting latest runs. Explicit --agent-run is not filtered.",
    )
    parser.add_argument("--json", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    conn = sqlite3.connect(args.db_path)
    conn.row_factory = sqlite3.Row
    try:
        agent_runs = resolve_agent_runs(
            conn,
            explicit_agent_runs=args.agent_run,
            latest_agents=args.agent,
            use_default_agents=args.default_agents or not args.agent_run and not args.agent,
            min_race_count=args.min_race_count,
        )
        summary = compare_agent_runs(
            conn=conn,
            agent_runs=agent_runs,
            start_date=args.start_date,
            end_date=args.end_date,
            jra_only=args.jra_only,
            top_n=args.top_n,
        )
        if args.json:
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        else:
            print(render_summary(summary))
    finally:
        conn.close()


def resolve_agent_runs(
    conn: sqlite3.Connection,
    explicit_agent_runs: list[str],
    latest_agents: list[str],
    use_default_agents: bool,
    min_race_count: int,
) -> list[AgentRun]:
    runs: dict[str, str] = {}
    for value in explicit_agent_runs:
        if "=" not in value:
            raise SystemExit("--agent-run must use AGENT_ID=PREDICTION_RUN_ID format.")
        agent_id, prediction_run_id = value.split("=", 1)
        runs[agent_id.strip()] = prediction_run_id.strip()

    selected_latest_agents = list(latest_agents)
    if use_default_agents:
        selected_latest_agents.extend(DEFAULT_AGENTS)

    for agent_id in selected_latest_agents:
        if agent_id in runs:
            continue
        latest = find_latest_prediction_run_id(conn, agent_id, min_race_count=min_race_count)
        if latest is not None:
            runs[agent_id] = latest

    if not runs:
        raise SystemExit("No agent runs found.")
    return [AgentRun(agent_id=agent_id, prediction_run_id=run_id) for agent_id, run_id in sorted(runs.items())]


def find_latest_prediction_run_id(
    conn: sqlite3.Connection,
    agent_id: str,
    *,
    min_race_count: int,
) -> str | None:
    row = conn.execute(
        """
        SELECT
          s.prediction_run_id,
          COUNT(DISTINCT s.race_id) AS race_count,
          COALESCE(MAX(pr.finished_at), MAX(pr.created_at), MAX(s.generated_at)) AS latest_at
        FROM agent_scores s
        LEFT JOIN prediction_runs pr
          ON pr.prediction_run_id = s.prediction_run_id
        WHERE s.agent_id = ?
        GROUP BY s.prediction_run_id
        HAVING COUNT(DISTINCT s.race_id) >= ?
        ORDER BY latest_at DESC
        LIMIT 1
        """,
        [agent_id, min_race_count],
    ).fetchone()
    return None if row is None else str(row["prediction_run_id"])


def compare_agent_runs(
    *,
    conn: sqlite3.Connection,
    agent_runs: list[AgentRun],
    start_date: str | None,
    end_date: str | None,
    jra_only: bool,
    top_n: int,
) -> dict[str, Any]:
    agent_rows = {
        spec.agent_id: fetch_agent_rows(
            conn,
            spec,
            start_date=start_date,
            end_date=end_date,
            jra_only=jra_only,
        )
        for spec in agent_runs
    }
    payout_map = fetch_payout_map(conn, agent_rows)
    agent_summaries = [
        summarize_agent(spec, agent_rows[spec.agent_id], payout_map, top_n=top_n)
        for spec in agent_runs
    ]
    overlap = build_overlap_summary(agent_rows, top_n=top_n)
    return {
        "scope": "jra_only" if jra_only else "all",
        "start_date": start_date,
        "end_date": end_date,
        "top_n": top_n,
        "agent_runs": [
            {"agent_id": spec.agent_id, "prediction_run_id": spec.prediction_run_id}
            for spec in agent_runs
        ],
        "agents": agent_summaries,
        "overlap": overlap,
    }


def fetch_agent_rows(
    conn: sqlite3.Connection,
    spec: AgentRun,
    *,
    start_date: str | None,
    end_date: str | None,
    jra_only: bool,
) -> list[sqlite3.Row]:
    clauses = ["s.prediction_run_id = ?", "s.agent_id = ?"]
    params: list[Any] = [spec.prediction_run_id, spec.agent_id]
    if start_date is not None:
        clauses.append("r.date >= ?")
        params.append(start_date)
    if end_date is not None:
        clauses.append("r.date <= ?")
        params.append(end_date)
    if jra_only:
        placeholders = ",".join(["?"] * len(JRA_COURSE_NAMES))
        clauses.append(f"r.course_name IN ({placeholders})")
        params.extend(sorted(JRA_COURSE_NAMES))

    where_clause = " AND ".join(clauses)
    return conn.execute(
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
          r.surface,
          r.distance,
          r.class_name,
          rs.finish_position,
          rs.popularity,
          rs.win_odds,
          e.horse_no
        FROM agent_scores s
        INNER JOIN races r
          ON r.race_id = s.race_id
        LEFT JOIN results rs
          ON rs.race_id = s.race_id
         AND rs.horse_id = s.horse_id
        LEFT JOIN entries e
          ON e.race_id = s.race_id
         AND e.horse_id = s.horse_id
        WHERE {where_clause}
        ORDER BY r.date, s.race_id, COALESCE(s.rank, 999), e.horse_no
        """,
        params,
    ).fetchall()


def fetch_payout_map(
    conn: sqlite3.Connection,
    agent_rows: dict[str, list[sqlite3.Row]],
) -> dict[tuple[str, str, str], int]:
    race_ids = sorted({row["race_id"] for rows in agent_rows.values() for row in rows})
    if not race_ids:
        return {}
    payout_map: dict[tuple[str, str, str], int] = {}
    chunk_size = 900
    for index in range(0, len(race_ids), chunk_size):
        chunk = race_ids[index : index + chunk_size]
        placeholders = ",".join(["?"] * len(chunk))
        rows = conn.execute(
            f"""
            SELECT race_id, bet_type, selection_key, payout
            FROM payouts
            WHERE race_id IN ({placeholders})
              AND bet_type IN ('WIN', 'PLACE')
            """,
            chunk,
        ).fetchall()
        for row in rows:
            payout_map[(row["race_id"], row["bet_type"], row["selection_key"])] = int(row["payout"])
    return payout_map


def summarize_agent(
    spec: AgentRun,
    rows: list[sqlite3.Row],
    payout_map: dict[tuple[str, str, str], int],
    *,
    top_n: int,
) -> dict[str, Any]:
    scored_rows = [row for row in rows if row["rank"] is not None and row["raw_score"] is not None]
    unknown_rows = [
        row
        for row in rows
        if row["rank"] is None or row["raw_score"] is None or round(float(row["confidence"] or 0.0), 1) == 0.0
    ]
    rank_1_rows = [row for row in scored_rows if int(row["rank"]) == 1]
    rank_top_rows = [row for row in scored_rows if int(row["rank"]) <= top_n]
    return {
        "agent_id": spec.agent_id,
        "prediction_run_id": spec.prediction_run_id,
        "race_count": len({row["race_id"] for row in rows}),
        "runner_count": len(rows),
        "scored_count": len(scored_rows),
        "unknown_count": len(unknown_rows),
        "unknown_rate": ratio(len(unknown_rows), len(rows)),
        "raw_score_distribution": build_score_distribution([row["raw_score"] for row in scored_rows]),
        "normalized_score_distribution": build_score_distribution([row["normalized_score"] for row in scored_rows]),
        "confidence_distribution": build_distribution(
            [round(float(row["confidence"] or 0.0), 1) for row in rows]
        ),
        "rank_1": build_roi_summary(rank_1_rows, payout_map),
        f"rank_top{top_n}": build_roi_summary(rank_top_rows, payout_map),
        "unknown_group": build_roi_summary(unknown_rows, payout_map),
        "confidence_band_results": build_confidence_band_results(rows, payout_map),
        "popularity_band_rank1": build_popularity_band_results(rank_1_rows, payout_map),
        "surface_results_rank1": build_grouped_rank1_results(rank_1_rows, payout_map, key="surface"),
    }


def build_overlap_summary(
    agent_rows: dict[str, list[sqlite3.Row]],
    *,
    top_n: int,
) -> list[dict[str, Any]]:
    per_agent = {agent_id: build_race_rank_sets(rows, top_n=top_n) for agent_id, rows in agent_rows.items()}
    agent_ids = sorted(per_agent)
    result: list[dict[str, Any]] = []
    for left_index, left_agent in enumerate(agent_ids):
        for right_agent in agent_ids[left_index + 1 :]:
            left = per_agent[left_agent]
            right = per_agent[right_agent]
            common_races = sorted(set(left) & set(right))
            rank1_compared = 0
            rank1_same = 0
            topn_compared = 0
            topn_intersection_total = 0
            for race_id in common_races:
                left_rank1 = left[race_id]["rank1"]
                right_rank1 = right[race_id]["rank1"]
                if left_rank1 is not None and right_rank1 is not None:
                    rank1_compared += 1
                    if left_rank1 == right_rank1:
                        rank1_same += 1
                left_top = left[race_id]["top"]
                right_top = right[race_id]["top"]
                if left_top and right_top:
                    topn_compared += 1
                    topn_intersection_total += len(left_top & right_top)
            result.append(
                {
                    "left_agent_id": left_agent,
                    "right_agent_id": right_agent,
                    "common_race_count": len(common_races),
                    "rank1_compared_count": rank1_compared,
                    "rank1_same_count": rank1_same,
                    "rank1_same_rate": ratio(rank1_same, rank1_compared),
                    f"top{top_n}_compared_count": topn_compared,
                    f"top{top_n}_avg_overlap_count": round(topn_intersection_total / topn_compared, 4)
                    if topn_compared
                    else 0.0,
                    f"top{top_n}_overlap_rate": ratio(topn_intersection_total, topn_compared * top_n),
                }
            )
    return result


def build_race_rank_sets(rows: list[sqlite3.Row], *, top_n: int) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[sqlite3.Row]] = {}
    for row in rows:
        grouped.setdefault(row["race_id"], []).append(row)
    result: dict[str, dict[str, Any]] = {}
    for race_id, race_rows in grouped.items():
        rank1 = next((row["horse_id"] for row in race_rows if row["rank"] == 1), None)
        top = {
            row["horse_id"]
            for row in race_rows
            if row["rank"] is not None and int(row["rank"]) <= top_n
        }
        result[race_id] = {"rank1": rank1, "top": top}
    return result


def build_roi_summary(
    rows: list[sqlite3.Row],
    payout_map: dict[tuple[str, str, str], int],
) -> dict[str, Any]:
    win_count = 0
    place_count = 0
    win_return = 0
    place_return = 0
    finish_positions: list[int] = []
    for row in rows:
        finish_position = to_int(row["finish_position"])
        if finish_position is not None:
            finish_positions.append(finish_position)
            if finish_position == 1:
                win_count += 1
            if finish_position <= 3:
                place_count += 1
        horse_no = to_int(row["horse_no"])
        if horse_no is not None:
            horse_key = f"{horse_no:02d}"
            win_return += payout_map.get((row["race_id"], "WIN", horse_key), 0)
            place_return += payout_map.get((row["race_id"], "PLACE", horse_key), 0)
    return {
        "selections": len(rows),
        "win_count": win_count,
        "place_count": place_count,
        "win_rate": ratio(win_count, len(rows)),
        "place_rate": ratio(place_count, len(rows)),
        "win_roi": roi(win_return, len(rows)),
        "place_roi": roi(place_return, len(rows)),
        "avg_finish_position": round(sum(finish_positions) / len(finish_positions), 4)
        if finish_positions
        else None,
    }


def build_confidence_band_results(
    rows: list[sqlite3.Row],
    payout_map: dict[tuple[str, str, str], int],
) -> list[dict[str, Any]]:
    bands = [
        ("0.0", lambda value: value == 0.0),
        ("0.1-0.2", lambda value: 0.0 < value <= 0.2),
        ("0.3-0.4", lambda value: 0.3 <= value <= 0.4),
        ("0.5-0.6", lambda value: 0.5 <= value <= 0.6),
        ("0.7", lambda value: value == 0.7),
        ("0.8-0.9", lambda value: 0.8 <= value <= 0.9),
        ("1.0", lambda value: value == 1.0),
    ]
    result: list[dict[str, Any]] = []
    for label, matcher in bands:
        band_rows = [row for row in rows if matcher(round(float(row["confidence"] or 0.0), 1))]
        summary = build_roi_summary(band_rows, payout_map)
        summary["band"] = label
        result.append(summary)
    return result


def build_popularity_band_results(
    rows: list[sqlite3.Row],
    payout_map: dict[tuple[str, str, str], int],
) -> list[dict[str, Any]]:
    bands = [
        ("1", lambda value: value == 1),
        ("2-3", lambda value: value is not None and 2 <= value <= 3),
        ("4-6", lambda value: value is not None and 4 <= value <= 6),
        ("7-9", lambda value: value is not None and 7 <= value <= 9),
        ("10+", lambda value: value is not None and value >= 10),
        ("unknown", lambda value: value is None),
    ]
    result: list[dict[str, Any]] = []
    for label, matcher in bands:
        band_rows = [row for row in rows if matcher(to_int(row["popularity"]))]
        summary = build_roi_summary(band_rows, payout_map)
        summary["band"] = label
        result.append(summary)
    return result


def build_grouped_rank1_results(
    rows: list[sqlite3.Row],
    payout_map: dict[tuple[str, str, str], int],
    *,
    key: str,
) -> list[dict[str, Any]]:
    grouped: dict[str, list[sqlite3.Row]] = {}
    for row in rows:
        grouped.setdefault(str(row[key] or "UNKNOWN"), []).append(row)
    result: list[dict[str, Any]] = []
    for group_key in sorted(grouped):
        summary = build_roi_summary(grouped[group_key], payout_map)
        summary[key] = group_key
        result.append(summary)
    return result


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


def roi(total_return: int, selections: int) -> float:
    if selections == 0:
        return 0.0
    return round(total_return / (selections * 100), 4)


def to_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def render_summary(summary: dict[str, Any]) -> str:
    lines = [
        "multi_agent_validation_summary",
        f"scope: {summary['scope']}",
        f"start_date: {summary['start_date']}",
        f"end_date: {summary['end_date']}",
        f"top_n: {summary['top_n']}",
        "",
        "agent_runs:",
    ]
    for run in summary["agent_runs"]:
        lines.append(f"- {run['agent_id']}: {run['prediction_run_id']}")

    lines.append("")
    lines.append("agent_results:")
    for agent in summary["agents"]:
        top_key = f"rank_top{summary['top_n']}"
        lines.extend(
            [
                f"- {agent['agent_id']}",
                f"  race_count={agent['race_count']} runner_count={agent['runner_count']} "
                f"scored_count={agent['scored_count']} unknown_rate={agent['unknown_rate']}",
                f"  raw={agent['raw_score_distribution']} normalized={agent['normalized_score_distribution']}",
                f"  rank_1={agent['rank_1']}",
                f"  {top_key}={agent[top_key]}",
                f"  unknown_group={agent['unknown_group']}",
                f"  confidence={render_distribution_inline(agent['confidence_distribution'])}",
            ]
        )

    lines.append("")
    lines.append("agent_overlap:")
    for row in summary["overlap"]:
        top_key = f"top{summary['top_n']}_overlap_rate"
        lines.append(
            f"- {row['left_agent_id']} vs {row['right_agent_id']}: "
            f"common_race_count={row['common_race_count']} "
            f"rank1_same_rate={row['rank1_same_rate']} "
            f"{top_key}={row[top_key]}"
        )
    return "\n".join(lines)


def render_distribution_inline(rows: list[dict[str, Any]]) -> str:
    return ", ".join(f"{row['value']}:{row['count']}" for row in rows)


if __name__ == "__main__":
    main()
