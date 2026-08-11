from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.features.time_index import TimeIndexGenerator


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate Time Index MVP features.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2024_race_difn.db",
        help="SQLite database path",
    )
    parser.add_argument("--start-date", default="2024-01-01")
    parser.add_argument("--end-date", default="2024-01-31")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    generator = TimeIndexGenerator(args.db_path)
    baseline_count, score_count = generator.generate(args.start_date, args.end_date)
    print(json.dumps({
        "db_path": args.db_path,
        "start_date": args.start_date,
        "end_date": args.end_date,
        "baseline_count": baseline_count,
        "score_count": score_count,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
