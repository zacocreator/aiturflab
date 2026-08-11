from __future__ import annotations

import argparse
import json
import sqlite3
from collections import Counter, defaultdict


MARK_MAIN = "\u25ce"   # ◎
MARK_SECOND = "\u25cb"  # ○
MARK_VALUE = "\u25b2"  # ▲
MARK_DELTA = "\u25b3"  # △
MARK_STAR = "\u2606"   # ☆


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate saved Prediction Agent v0 outputs.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path",
    )
    parser.add_argument("--prediction-run-id", required=True)
    parser.add_argument("--agent-id", default="index_agent_v0")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    conn = sqlite3.connect(args.db_path)
    conn.row_factory = sqlite3.Row
    try:
        rows = load_prediction_rows(conn, args.prediction_run_id, args.agent_id)
        payout_map = load_payout_map(conn, rows)
        summary = build_summary(
            rows=rows,
            payout_map=payout_map,
            db_path=args.db_path,
            prediction_run_id=args.prediction_run_id,
            agent_id=args.agent_id,
        )
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    finally:
        conn.close()


def load_prediction_rows(conn: sqlite3.Connection, prediction_run_id: str, agent_id: str) -> list[dict[str, object]]:
    sql = """
        SELECT
          ap.prediction_run_id,
          ap.race_id,
          ap.horse_id,
          ap.agent_id,
          ap.mark,
          ap.predicted_rank,
          ap.evaluation_summary,
          ap.metadata_json,
          ap.recommended_flag,
          ap.hidden_pick_flag,
          ap.eliminate_flag,
          ap.confidence,
          s.rank AS strength_rank,
          s.raw_score,
          s.normalized_score,
          e.horse_no,
          r.date,
          rs.finish_position,
          rs.popularity,
          rs.win_odds
        FROM agent_predictions ap
        INNER JOIN agent_scores s
          ON s.prediction_run_id = ap.prediction_run_id
         AND s.race_id = ap.race_id
         AND s.horse_id = ap.horse_id
         AND s.agent_id = ap.agent_id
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
        ORDER BY r.date, ap.race_id, e.horse_no
    """
    result: list[dict[str, object]] = []
    for row in conn.execute(sql, [prediction_run_id, agent_id]).fetchall():
        metadata = parse_metadata_json(row["metadata_json"])
        result.append(
            {
                "prediction_run_id": row["prediction_run_id"],
                "race_id": row["race_id"],
                "horse_id": row["horse_id"],
                "mark": row["mark"],
                "predicted_rank": int_or_none(row["predicted_rank"]),
                "recommended_flag": int_or_none(row["recommended_flag"]),
                "hidden_pick_flag": int_or_none(row["hidden_pick_flag"]),
                "eliminate_flag": int_or_none(row["eliminate_flag"]),
                "confidence": float_or_none(row["confidence"]),
                "strength_rank": int_or_none(row["strength_rank"]),
                "raw_score": float_or_none(row["raw_score"]),
                "normalized_score": float_or_none(row["normalized_score"]),
                "horse_no": int(row["horse_no"]),
                "date": row["date"],
                "finish_position": int_or_none(row["finish_position"]),
                "popularity": int_or_none(row["popularity"]),
                "win_odds": float_or_none(row["win_odds"]),
                "value_score": metadata.get("value_score"),
                "value_rank": metadata.get("value_rank"),
                "popularity_rank": metadata.get("popularity_rank"),
                "feature_confidence": metadata.get("feature_confidence"),
                "recent_n_runs": metadata.get("recent_n_runs"),
                "days_since_last_race": metadata.get("days_since_last_race"),
                "danger_flag": metadata.get("danger_flag"),
            }
        )
    return result


def load_payout_map(
    conn: sqlite3.Connection, rows: list[dict[str, object]]
) -> dict[tuple[str, str, str], int]:
    race_ids = sorted({str(row["race_id"]) for row in rows})
    if not race_ids:
        return {}
    placeholders = ",".join(["?"] * len(race_ids))
    sql = f"""
        SELECT race_id, bet_type, selection_key, payout
        FROM payouts
        WHERE race_id IN ({placeholders})
          AND bet_type IN ('WIN', 'PLACE')
    """
    return {
        (row["race_id"], row["bet_type"], row["selection_key"]): int(row["payout"])
        for row in conn.execute(sql, race_ids).fetchall()
    }


def build_summary(
    rows: list[dict[str, object]],
    payout_map: dict[tuple[str, str, str], int],
    db_path: str,
    prediction_run_id: str,
    agent_id: str,
) -> dict[str, object]:
    mark_counts = Counter((row["mark"] or "(none)") for row in rows)

    summary = {
        "db_path": db_path,
        "prediction_run_id": prediction_run_id,
        "agent_id": agent_id,
        "agent_scores_count": len(rows),
        "agent_predictions_count": len(rows),
        "mark_counts": [{"mark": mark, "count": mark_counts[mark]} for mark in sorted(mark_counts)],
        "strength_rank_1": bucket_summary(rows, payout_map, lambda row: row["strength_rank"] == 1),
        "value_rank_1": bucket_summary(rows, payout_map, lambda row: row["value_rank"] == 1),
        "mark_main": bucket_summary(rows, payout_map, lambda row: row["mark"] == MARK_MAIN),
        "mark_second": bucket_summary(rows, payout_map, lambda row: row["mark"] == MARK_SECOND),
        "mark_value": bucket_summary(rows, payout_map, lambda row: row["mark"] == MARK_VALUE),
        "mark_delta": bucket_summary(rows, payout_map, lambda row: row["mark"] == MARK_DELTA),
        "mark_star": bucket_summary(rows, payout_map, lambda row: row["mark"] == MARK_STAR),
        "avg_finish_by_strength_rank": avg_finish_by_rank(rows, "strength_rank"),
        "avg_finish_by_value_rank": avg_finish_by_rank(rows, "value_rank"),
        "popularity_stats": popularity_bucket_stats(rows),
        "odds_band_stats": odds_band_stats(rows),
        "sample_saved_predictions": sample_predictions(rows),
        "consistency_check": build_consistency_check(rows),
        "storage_note": (
            "Validation values are now read from metadata_json. "
            "evaluation_summary remains human-readable only."
        ),
    }
    return summary


def bucket_summary(
    rows: list[dict[str, object]],
    payout_map: dict[tuple[str, str, str], int],
    predicate,
) -> dict[str, object]:
    selected = [row for row in rows if predicate(row)]
    wins = sum(1 for row in selected if row["finish_position"] == 1)
    places = sum(1 for row in selected if row["finish_position"] is not None and row["finish_position"] <= 3)
    win_return = 0
    place_return = 0
    for row in selected:
        horse_key = f"{int(row['horse_no']):02d}"
        race_id = str(row["race_id"])
        win_return += payout_map.get((race_id, "WIN", horse_key), 0)
        place_return += payout_map.get((race_id, "PLACE", horse_key), 0)
    return {
        "selections": len(selected),
        "win_rate": ratio(wins, len(selected)),
        "place_rate": ratio(places, len(selected)),
        "win_roi": roi(win_return, len(selected)),
        "place_roi": roi(place_return, len(selected)),
    }


def avg_finish_by_rank(rows: list[dict[str, object]], key: str, max_rank: int = 10) -> list[dict[str, object]]:
    grouped: dict[int, list[int]] = defaultdict(list)
    for row in rows:
        rank = row[key]
        finish = row["finish_position"]
        if rank is None or finish is None:
            continue
        if int(rank) <= max_rank:
            grouped[int(rank)].append(int(finish))
    return [
        {
            key: rank,
            "avg_finish_position": round(sum(values) / len(values), 3),
            "count": len(values),
        }
        for rank, values in sorted(grouped.items())
    ]


def popularity_bucket_stats(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    buckets = {
        "1": [],
        "2-3": [],
        "4-6": [],
        "7-9": [],
        "10+": [],
    }
    for row in rows:
        popularity = row["popularity"]
        if popularity is None:
            continue
        if popularity == 1:
            buckets["1"].append(row)
        elif popularity <= 3:
            buckets["2-3"].append(row)
        elif popularity <= 6:
            buckets["4-6"].append(row)
        elif popularity <= 9:
            buckets["7-9"].append(row)
        else:
            buckets["10+"].append(row)
    return [basic_finish_stats(label, bucket_rows) for label, bucket_rows in buckets.items()]


def odds_band_stats(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    buckets = {
        "<5": [],
        "5-9.9": [],
        "10-19.9": [],
        "20-49.9": [],
        "50+": [],
    }
    for row in rows:
        odds = row["win_odds"]
        if odds is None:
            continue
        if odds < 5:
            buckets["<5"].append(row)
        elif odds < 10:
            buckets["5-9.9"].append(row)
        elif odds < 20:
            buckets["10-19.9"].append(row)
        elif odds < 50:
            buckets["20-49.9"].append(row)
        else:
            buckets["50+"].append(row)
    return [basic_finish_stats(label, bucket_rows) for label, bucket_rows in buckets.items()]


def basic_finish_stats(label: str, rows: list[dict[str, object]]) -> dict[str, object]:
    wins = sum(1 for row in rows if row["finish_position"] == 1)
    places = sum(1 for row in rows if row["finish_position"] is not None and row["finish_position"] <= 3)
    return {
        "bucket": label,
        "count": len(rows),
        "win_rate": ratio(wins, len(rows)),
        "place_rate": ratio(places, len(rows)),
    }


def sample_predictions(rows: list[dict[str, object]], limit: int = 40) -> list[dict[str, object]]:
    samples = [row for row in rows if row["mark"] is not None]
    samples.sort(
        key=lambda row: (
            row["date"],
            row["race_id"],
            row["predicted_rank"] if row["predicted_rank"] is not None else 999,
            row["horse_no"],
        )
    )
    return samples[:limit]


def build_consistency_check(rows: list[dict[str, object]]) -> dict[str, object]:
    mark_values = {row["mark"] for row in rows if row["mark"] is not None}
    expected_marks = {MARK_MAIN, MARK_SECOND, MARK_VALUE, MARK_DELTA, MARK_STAR}
    return {
        "stored_marks_detected": sorted(mark_values),
        "expected_marks": sorted(expected_marks),
        "all_expected_marks_present": expected_marks.issubset(mark_values),
        "value_rank_available_count": sum(1 for row in rows if row["value_rank"] is not None),
        "metadata_json_available_count": sum(1 for row in rows if row["value_score"] is not None),
    }


def parse_metadata_json(value: object) -> dict[str, object]:
    if not isinstance(value, str) or not value:
        return {}
    try:
        data = json.loads(value)
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def int_or_none(value: object) -> int | None:
    return None if value is None else int(value)


def float_or_none(value: object) -> float | None:
    return None if value is None else float(value)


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
