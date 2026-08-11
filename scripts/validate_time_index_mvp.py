from __future__ import annotations

import argparse
import json
import math
import sqlite3
from datetime import date


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate Time Index usefulness before prediction-agent implementation.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2024_race_difn.db",
        help="SQLite database path",
    )
    parser.add_argument("--start-date", default="2021-01-01")
    parser.add_argument("--end-date", default=str(date.today()))
    parser.add_argument("--feature-version", default="feature_v0.1.0")
    parser.add_argument("--min-confidence", type=float, default=0.6)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    conn = sqlite3.connect(args.db_path)
    conn.row_factory = sqlite3.Row
    try:
        prepare_temp_tables(conn, args.start_date, args.end_date, args.feature_version, args.min_confidence)
        summary = build_summary(conn, args)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    finally:
        conn.close()


def prepare_temp_tables(
    conn: sqlite3.Connection,
    start_date: str,
    end_date: str,
    feature_version: str,
    min_confidence: float,
) -> None:
    conn.executescript(
        """
        DROP TABLE IF EXISTS temp_target_races;
        DROP TABLE IF EXISTS temp_eligible_runners;
        """
    )

    conn.execute(
        """
        CREATE TEMP TABLE temp_target_races AS
        SELECT DISTINCT r.race_id
        FROM races r
        INNER JOIN payouts p
          ON p.race_id = r.race_id
        WHERE r.date BETWEEN ? AND ?
        """,
        [start_date, end_date],
    )

    conn.execute(
        """
        CREATE TEMP TABLE temp_eligible_runners AS
        WITH ranked AS (
          SELECT
            s.race_id,
            s.horse_id,
            e.horse_no,
            rs.finish_position,
            rs.popularity,
            rs.win_odds,
            s.time_index_score,
            s.time_index_confidence,
            COALESCE(b.match_level, 'none') AS match_level,
            ROW_NUMBER() OVER (
              PARTITION BY s.race_id
              ORDER BY s.time_index_score DESC, s.time_index_confidence DESC, e.horse_no ASC
            ) AS score_rank
          FROM result_time_index_scores s
          INNER JOIN temp_target_races tr
            ON tr.race_id = s.race_id
          INNER JOIN entries e
            ON e.race_id = s.race_id
           AND e.horse_id = s.horse_id
          INNER JOIN results rs
            ON rs.race_id = s.race_id
           AND rs.horse_id = s.horse_id
          LEFT JOIN time_index_baselines b
            ON b.baseline_id = s.baseline_id
          WHERE s.feature_version = ?
            AND s.time_index_confidence >= ?
            AND s.time_index_score IS NOT NULL
        )
        SELECT * FROM ranked
        """,
        [feature_version, min_confidence],
    )

    conn.executescript(
        """
        CREATE INDEX IF NOT EXISTS idx_temp_target_races_race ON temp_target_races (race_id);
        CREATE INDEX IF NOT EXISTS idx_temp_eligible_runners_race_rank ON temp_eligible_runners (race_id, score_rank);
        CREATE INDEX IF NOT EXISTS idx_temp_eligible_runners_rank ON temp_eligible_runners (score_rank);
        CREATE INDEX IF NOT EXISTS idx_temp_eligible_runners_conf ON temp_eligible_runners (time_index_confidence);
        CREATE INDEX IF NOT EXISTS idx_temp_eligible_runners_match ON temp_eligible_runners (match_level);
        """
    )
    conn.commit()


def build_summary(conn: sqlite3.Connection, args: argparse.Namespace) -> dict[str, object]:
    race_count = fetch_scalar(conn, "SELECT COUNT(DISTINCT race_id) FROM temp_eligible_runners")
    runner_count = fetch_scalar(conn, "SELECT COUNT(*) FROM temp_eligible_runners")

    top1 = build_top_bucket_summary(conn, score_rank_condition="= 1")
    top3 = build_top_bucket_summary(conn, score_rank_condition="<= 3")

    avg_finish_by_rank = [
        {
            "score_rank": row["score_rank"],
            "avg_finish_position": round(row["avg_finish_position"], 3),
            "count": row["count"],
        }
        for row in conn.execute(
            """
            SELECT
              score_rank,
              AVG(finish_position) AS avg_finish_position,
              COUNT(*) AS count
            FROM temp_eligible_runners
            WHERE finish_position IS NOT NULL
              AND score_rank <= 10
            GROUP BY score_rank
            ORDER BY score_rank
            """
        ).fetchall()
    ]

    score_vs_popularity = build_correlation_summary(
        conn,
        "SELECT time_index_score, popularity FROM temp_eligible_runners WHERE popularity IS NOT NULL",
    )
    score_vs_win_odds = build_correlation_summary(
        conn,
        "SELECT time_index_score, win_odds FROM temp_eligible_runners WHERE win_odds IS NOT NULL",
    )

    confidence_stats = [
        {
            "confidence": row["confidence_bucket"],
            "count": row["count"],
            "win_rate": ratio(row["wins"], row["count"]),
            "place_rate": ratio(row["places"], row["count"]),
        }
        for row in conn.execute(
            """
            SELECT
              ROUND(time_index_confidence, 1) AS confidence_bucket,
              COUNT(*) AS count,
              SUM(CASE WHEN finish_position = 1 THEN 1 ELSE 0 END) AS wins,
              SUM(CASE WHEN finish_position <= 3 THEN 1 ELSE 0 END) AS places
            FROM temp_eligible_runners
            GROUP BY ROUND(time_index_confidence, 1)
            ORDER BY confidence_bucket
            """
        ).fetchall()
    ]

    match_level_stats = [
        {
            "match_level": row["match_level"],
            "count": row["count"],
            "win_rate": ratio(row["wins"], row["count"]),
            "place_rate": ratio(row["places"], row["count"]),
        }
        for row in conn.execute(
            """
            SELECT
              match_level,
              COUNT(*) AS count,
              SUM(CASE WHEN finish_position = 1 THEN 1 ELSE 0 END) AS wins,
              SUM(CASE WHEN finish_position <= 3 THEN 1 ELSE 0 END) AS places
            FROM temp_eligible_runners
            GROUP BY match_level
            ORDER BY match_level
            """
        ).fetchall()
    ]

    return {
        "db_path": args.db_path,
        "start_date": args.start_date,
        "end_date": args.end_date,
        "feature_version": args.feature_version,
        "min_confidence": args.min_confidence,
        "race_count": race_count,
        "runner_count": runner_count,
        "top1": top1,
        "top3": top3,
        "avg_finish_by_score_rank": avg_finish_by_rank,
        "score_vs_popularity": score_vs_popularity,
        "score_vs_win_odds": score_vs_win_odds,
        "confidence_stats": confidence_stats,
        "match_level_stats": match_level_stats,
    }


def build_top_bucket_summary(conn: sqlite3.Connection, score_rank_condition: str) -> dict[str, object]:
    selection_rows = conn.execute(
        f"""
        SELECT
          race_id,
          horse_no,
          finish_position
        FROM temp_eligible_runners
        WHERE score_rank {score_rank_condition}
        """
    ).fetchall()

    selection_count = len(selection_rows)
    race_count = len({row["race_id"] for row in selection_rows})
    wins = sum(1 for row in selection_rows if row["finish_position"] == 1)
    places = sum(1 for row in selection_rows if row["finish_position"] is not None and row["finish_position"] <= 3)

    win_return = 0
    place_return = 0
    for row in selection_rows:
        horse_key = f"{row['horse_no']:02d}"
        win = conn.execute(
            "SELECT payout FROM payouts WHERE race_id = ? AND bet_type = 'WIN' AND selection_key = ?",
            [row["race_id"], horse_key],
        ).fetchone()
        place = conn.execute(
            "SELECT payout FROM payouts WHERE race_id = ? AND bet_type = 'PLACE' AND selection_key = ?",
            [row["race_id"], horse_key],
        ).fetchone()
        win_return += 0 if win is None else win[0]
        place_return += 0 if place is None else place[0]

    return {
        "races" if score_rank_condition == "= 1" else "selections": race_count if score_rank_condition == "= 1" else selection_count,
        "win_rate": ratio(wins, selection_count),
        "place_rate": ratio(places, selection_count),
        "win_roi": roi(win_return, selection_count),
        "place_roi": roi(place_return, selection_count),
    }


def build_correlation_summary(conn: sqlite3.Connection, sql: str) -> dict[str, object]:
    rows = conn.execute(sql).fetchall()
    pairs = [(float(row[0]), float(row[1])) for row in rows]
    return {
        "pearson_correlation": round(pearson(pairs), 4),
        "count": len(pairs),
    }


def fetch_scalar(conn: sqlite3.Connection, sql: str) -> int:
    return int(conn.execute(sql).fetchone()[0])


def ratio(numerator: float, denominator: float) -> float:
    if not denominator:
        return 0.0
    return round(numerator / denominator, 4)


def roi(total_return: int, selections: int) -> float:
    if not selections:
        return 0.0
    return round(total_return / (selections * 100), 4)


def pearson(pairs: list[tuple[float, float]]) -> float:
    if len(pairs) < 2:
        return 0.0
    xs = [item[0] for item in pairs]
    ys = [item[1] for item in pairs]
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    cov = sum((x - mean_x) * (y - mean_y) for x, y in pairs)
    var_x = sum((x - mean_x) ** 2 for x in xs)
    var_y = sum((y - mean_y) ** 2 for y in ys)
    if var_x == 0 or var_y == 0:
        return 0.0
    return cov / math.sqrt(var_x * var_y)


if __name__ == "__main__":
    main()
