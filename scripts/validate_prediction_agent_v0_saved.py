from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import date


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate saved Prediction Agent v0 outputs.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path",
    )
    parser.add_argument(
        "--prediction-run-id",
        required=True,
        help="Target prediction_run_id",
    )
    parser.add_argument("--agent-id", default="index_agent_v0")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    conn = sqlite3.connect(args.db_path)
    conn.row_factory = sqlite3.Row
    try:
        prepare_temp_tables(conn, args.prediction_run_id, args.agent_id)
        summary = build_summary(conn, args.prediction_run_id, args.agent_id, args.db_path)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    finally:
        conn.close()


def prepare_temp_tables(conn: sqlite3.Connection, prediction_run_id: str, agent_id: str) -> None:
    conn.executescript(
        """
        DROP TABLE IF EXISTS temp_saved_predictions;
        DROP TABLE IF EXISTS temp_payouts;
        """
    )

    conn.execute(
        """
        CREATE TEMP TABLE temp_saved_predictions AS
        SELECT
          ap.prediction_run_id,
          ap.race_id,
          ap.horse_id,
          ap.agent_id,
          ap.mark,
          ap.predicted_rank,
          ap.recommended_flag,
          ap.hidden_pick_flag,
          ap.eliminate_flag,
          ap.confidence,
          aps.rank AS strength_rank,
          aps.raw_score,
          aps.normalized_score,
          e.horse_no,
          r.date,
          rs.finish_position
        FROM agent_predictions ap
        INNER JOIN agent_scores aps
          ON aps.prediction_run_id = ap.prediction_run_id
         AND aps.race_id = ap.race_id
         AND aps.horse_id = ap.horse_id
         AND aps.agent_id = ap.agent_id
        INNER JOIN entries e
          ON e.race_id = ap.race_id
         AND e.horse_id = ap.horse_id
        INNER JOIN races r
          ON r.race_id = ap.race_id
        INNER JOIN results rs
          ON rs.race_id = ap.race_id
         AND rs.horse_id = ap.horse_id
        WHERE ap.prediction_run_id = ?
          AND ap.agent_id = ?
        """,
        [prediction_run_id, agent_id],
    )

    conn.execute(
        """
        CREATE TEMP TABLE temp_payouts AS
        SELECT
          race_id,
          bet_type,
          selection_key,
          payout
        FROM payouts
        WHERE race_id IN (SELECT DISTINCT race_id FROM temp_saved_predictions)
          AND bet_type IN ('WIN', 'PLACE')
        """,
    )

    conn.executescript(
        """
        CREATE INDEX IF NOT EXISTS idx_temp_saved_predictions_rank ON temp_saved_predictions (strength_rank);
        CREATE INDEX IF NOT EXISTS idx_temp_saved_predictions_mark ON temp_saved_predictions (mark);
        CREATE INDEX IF NOT EXISTS idx_temp_saved_predictions_race ON temp_saved_predictions (race_id);
        CREATE INDEX IF NOT EXISTS idx_temp_payouts_race ON temp_payouts (race_id, bet_type, selection_key);
        """
    )
    conn.commit()


def build_summary(
    conn: sqlite3.Connection,
    prediction_run_id: str,
    agent_id: str,
    db_path: str,
) -> dict[str, object]:
    agent_scores_count = fetch_scalar(
        conn,
        "SELECT COUNT(*) FROM agent_scores WHERE prediction_run_id = ? AND agent_id = ?",
        [prediction_run_id, agent_id],
    )
    agent_predictions_count = fetch_scalar(
        conn,
        "SELECT COUNT(*) FROM agent_predictions WHERE prediction_run_id = ? AND agent_id = ?",
        [prediction_run_id, agent_id],
    )

    mark_counts = [
        dict(row)
        for row in conn.execute(
            """
            SELECT COALESCE(mark, '(none)') AS mark, COUNT(*) AS count
            FROM temp_saved_predictions
            GROUP BY COALESCE(mark, '(none)')
            ORDER BY mark
            """
        ).fetchall()
    ]

    strength_rank_1 = build_bucket_summary(conn, "strength_rank = 1")

    mark_main = build_bucket_summary(conn, "mark = '◎'")
    mark_second = build_bucket_summary(conn, "mark = '○'")
    mark_value = build_bucket_summary(conn, "mark = '▲'")
    mark_delta = build_bucket_summary(conn, "mark = '△'")
    mark_star = build_bucket_summary(conn, "mark = '☆'")

    sample_races = [
        dict(row)
        for row in conn.execute(
            """
            SELECT
              race_id,
              date,
              horse_no,
              mark,
              predicted_rank,
              strength_rank,
              raw_score,
              normalized_score,
              finish_position
            FROM temp_saved_predictions
            WHERE mark IS NOT NULL
            ORDER BY date, race_id, predicted_rank, horse_no
            LIMIT 40
            """
        ).fetchall()
    ]

    return {
        "db_path": db_path,
        "prediction_run_id": prediction_run_id,
        "agent_id": agent_id,
        "agent_scores_count": agent_scores_count,
        "agent_predictions_count": agent_predictions_count,
        "mark_counts": mark_counts,
        "strength_rank_1": strength_rank_1,
        "mark_main": mark_main,
        "mark_second": mark_second,
        "mark_value": mark_value,
        "mark_delta": mark_delta,
        "mark_star": mark_star,
        "sample_saved_predictions": sample_races,
    }


def build_bucket_summary(conn: sqlite3.Connection, where_clause: str) -> dict[str, object]:
    selection_rows = conn.execute(
        f"""
        SELECT
          race_id,
          horse_no,
          finish_position
        FROM temp_saved_predictions
        WHERE {where_clause}
        """
    ).fetchall()

    selection_count = len(selection_rows)
    wins = sum(1 for row in selection_rows if row["finish_position"] == 1)
    places = sum(1 for row in selection_rows if row["finish_position"] is not None and row["finish_position"] <= 3)

    win_return = 0
    place_return = 0
    for row in selection_rows:
        horse_key = f"{row['horse_no']:02d}"
        win = conn.execute(
            "SELECT payout FROM temp_payouts WHERE race_id = ? AND bet_type = 'WIN' AND selection_key = ?",
            [row["race_id"], horse_key],
        ).fetchone()
        place = conn.execute(
            "SELECT payout FROM temp_payouts WHERE race_id = ? AND bet_type = 'PLACE' AND selection_key = ?",
            [row["race_id"], horse_key],
        ).fetchone()
        win_return += 0 if win is None else win[0]
        place_return += 0 if place is None else place[0]

    return {
        "selections": selection_count,
        "win_rate": ratio(wins, selection_count),
        "place_rate": ratio(places, selection_count),
        "win_roi": roi(win_return, selection_count),
        "place_roi": roi(place_return, selection_count),
    }


def fetch_scalar(conn: sqlite3.Connection, sql: str, params: list[object]) -> int:
    return int(conn.execute(sql, params).fetchone()[0])


def ratio(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round(numerator / denominator, 4)


def roi(total_return: int, selections: int) -> float:
    if selections == 0:
        return 0.0
    return round(total_return / (selections * 100), 4)


if __name__ == "__main__":
    main()
