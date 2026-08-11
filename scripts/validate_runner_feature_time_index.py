from __future__ import annotations

import argparse
import json
import math
import sqlite3
from datetime import date


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate runner_feature_time_index usefulness before prediction-agent implementation."
    )
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path",
    )
    parser.add_argument("--start-date", default="2021-01-01")
    parser.add_argument("--end-date", default=str(date.today()))
    parser.add_argument("--feature-version", default="feature_v0.1.0")
    parser.add_argument("--min-confidence", type=float, default=0.6)
    parser.add_argument("--min-runs", type=int, default=3)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    conn = sqlite3.connect(args.db_path)
    conn.row_factory = sqlite3.Row
    try:
        prepare_temp_tables(conn, args.start_date, args.end_date, args.feature_version, args.min_confidence, args.min_runs)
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
    min_runs: int,
) -> None:
    conn.executescript(
        """
        DROP TABLE IF EXISTS temp_target_races;
        DROP TABLE IF EXISTS temp_feature_runners;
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
        CREATE TEMP TABLE temp_feature_runners AS
        WITH base AS (
          SELECT
            rf.race_id,
            rf.horse_id,
            e.horse_no,
            rs.finish_position,
            rs.popularity,
            rs.win_odds,
            rf.recent_n_runs,
            rf.recent_3_mean,
            rf.recent_5_mean,
            rf.recent_5_max,
            rf.recent_5_min,
            rf.last_time_index_score,
            rf.time_index_trend,
            rf.days_since_last_race,
            rf.same_course_mean,
            rf.same_distance_mean,
            rf.same_surface_mean,
            rf.feature_confidence,
            ROW_NUMBER() OVER (
              PARTITION BY rf.race_id
              ORDER BY rf.recent_5_mean DESC, rf.feature_confidence DESC, e.horse_no ASC
            ) AS recent_5_mean_rank,
            ROW_NUMBER() OVER (
              PARTITION BY rf.race_id
              ORDER BY rf.last_time_index_score DESC, rf.feature_confidence DESC, e.horse_no ASC
            ) AS last_time_index_score_rank,
            ROW_NUMBER() OVER (
              PARTITION BY rf.race_id
              ORDER BY rf.recent_3_mean DESC, rf.feature_confidence DESC, e.horse_no ASC
            ) AS recent_3_mean_rank
          FROM runner_feature_time_index rf
          INNER JOIN temp_target_races tr
            ON tr.race_id = rf.race_id
          INNER JOIN entries e
            ON e.race_id = rf.race_id
           AND e.horse_id = rf.horse_id
          INNER JOIN results rs
            ON rs.race_id = rf.race_id
           AND rs.horse_id = rf.horse_id
          WHERE rf.feature_version = ?
            AND rf.recent_n_runs >= ?
            AND rf.feature_confidence >= ?
            AND rf.recent_5_mean IS NOT NULL
        )
        SELECT * FROM base
        """,
        [feature_version, min_runs, min_confidence],
    )

    conn.executescript(
        """
        CREATE INDEX IF NOT EXISTS idx_temp_feature_runners_race ON temp_feature_runners (race_id);
        CREATE INDEX IF NOT EXISTS idx_temp_feature_runners_r5_rank ON temp_feature_runners (race_id, recent_5_mean_rank);
        CREATE INDEX IF NOT EXISTS idx_temp_feature_runners_last_rank ON temp_feature_runners (race_id, last_time_index_score_rank);
        CREATE INDEX IF NOT EXISTS idx_temp_feature_runners_r3_rank ON temp_feature_runners (race_id, recent_3_mean_rank);
        CREATE INDEX IF NOT EXISTS idx_temp_feature_runners_conf ON temp_feature_runners (feature_confidence);
        CREATE INDEX IF NOT EXISTS idx_temp_feature_runners_runs ON temp_feature_runners (recent_n_runs);
        """
    )
    conn.commit()


def build_summary(conn: sqlite3.Connection, args: argparse.Namespace) -> dict[str, object]:
    race_count = fetch_scalar(conn, "SELECT COUNT(DISTINCT race_id) FROM temp_feature_runners")
    runner_count = fetch_scalar(conn, "SELECT COUNT(*) FROM temp_feature_runners")

    recent5_top1 = build_top_bucket_summary(conn, "recent_5_mean_rank = 1")
    recent5_top3 = build_top_bucket_summary(conn, "recent_5_mean_rank <= 3")
    last_score_top1 = build_top_bucket_summary(conn, "last_time_index_score_rank = 1")
    recent3_top1 = build_top_bucket_summary(conn, "recent_3_mean_rank = 1")

    avg_finish_by_recent5_rank = [
        {
            "recent_5_mean_rank": row["recent_5_mean_rank"],
            "avg_finish_position": round(row["avg_finish_position"], 3),
            "count": row["count"],
        }
        for row in conn.execute(
            """
            SELECT
              recent_5_mean_rank,
              AVG(finish_position) AS avg_finish_position,
              COUNT(*) AS count
            FROM temp_feature_runners
            WHERE finish_position IS NOT NULL
              AND recent_5_mean_rank <= 10
            GROUP BY recent_5_mean_rank
            ORDER BY recent_5_mean_rank
            """
        ).fetchall()
    ]

    recent5_vs_popularity = build_correlation_summary(
        conn,
        "SELECT recent_5_mean, popularity FROM temp_feature_runners WHERE popularity IS NOT NULL",
    )
    recent5_vs_win_odds = build_correlation_summary(
        conn,
        "SELECT recent_5_mean, win_odds FROM temp_feature_runners WHERE win_odds IS NOT NULL",
    )

    confidence_stats = [
        {
            "feature_confidence": row["confidence_bucket"],
            "count": row["count"],
            "win_rate": ratio(row["wins"], row["count"]),
            "place_rate": ratio(row["places"], row["count"]),
        }
        for row in conn.execute(
            """
            SELECT
              ROUND(feature_confidence, 1) AS confidence_bucket,
              COUNT(*) AS count,
              SUM(CASE WHEN finish_position = 1 THEN 1 ELSE 0 END) AS wins,
              SUM(CASE WHEN finish_position <= 3 THEN 1 ELSE 0 END) AS places
            FROM temp_feature_runners
            GROUP BY ROUND(feature_confidence, 1)
            ORDER BY confidence_bucket
            """
        ).fetchall()
    ]

    recent_n_runs_stats = [
        {
            "recent_n_runs_bucket": row["run_bucket"],
            "count": row["count"],
            "win_rate": ratio(row["wins"], row["count"]),
            "place_rate": ratio(row["places"], row["count"]),
        }
        for row in conn.execute(
            """
            SELECT
              CASE
                WHEN recent_n_runs BETWEEN 3 AND 4 THEN '3-4'
                WHEN recent_n_runs BETWEEN 5 AND 9 THEN '5-9'
                WHEN recent_n_runs BETWEEN 10 AND 19 THEN '10-19'
                WHEN recent_n_runs BETWEEN 20 AND 29 THEN '20-29'
                ELSE '30+'
              END AS run_bucket,
              COUNT(*) AS count,
              SUM(CASE WHEN finish_position = 1 THEN 1 ELSE 0 END) AS wins,
              SUM(CASE WHEN finish_position <= 3 THEN 1 ELSE 0 END) AS places
            FROM temp_feature_runners
            GROUP BY run_bucket
            ORDER BY CASE run_bucket
              WHEN '3-4' THEN 1
              WHEN '5-9' THEN 2
              WHEN '10-19' THEN 3
              WHEN '20-29' THEN 4
              ELSE 5
            END
            """
        ).fetchall()
    ]

    return {
        "db_path": args.db_path,
        "start_date": args.start_date,
        "end_date": args.end_date,
        "feature_version": args.feature_version,
        "min_confidence": args.min_confidence,
        "min_runs": args.min_runs,
        "race_count": race_count,
        "runner_count": runner_count,
        "recent_5_mean_top1": recent5_top1,
        "recent_5_mean_top3": recent5_top3,
        "last_time_index_score_top1": last_score_top1,
        "recent_3_mean_top1": recent3_top1,
        "avg_finish_by_recent_5_mean_rank": avg_finish_by_recent5_rank,
        "recent_5_mean_vs_popularity": recent5_vs_popularity,
        "recent_5_mean_vs_win_odds": recent5_vs_win_odds,
        "feature_confidence_stats": confidence_stats,
        "recent_n_runs_stats": recent_n_runs_stats,
    }


def build_top_bucket_summary(conn: sqlite3.Connection, rank_condition: str) -> dict[str, object]:
    selection_rows = conn.execute(
        f"""
        SELECT
          race_id,
          horse_no,
          finish_position
        FROM temp_feature_runners
        WHERE {rank_condition}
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
        "selections": selection_count,
        "races": race_count,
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
