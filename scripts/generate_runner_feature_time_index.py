from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.features.time_index import RunnerFeatureTimeIndexGenerator


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate runner_feature_time_index for a target period.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path",
    )
    parser.add_argument("--start-date", default="2024-01-01")
    parser.add_argument("--end-date", default="2024-01-31")
    parser.add_argument("--feature-version", default="feature_v0.1.0")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    generator = RunnerFeatureTimeIndexGenerator(args.db_path)
    row_count = generator.generate(args.start_date, args.end_date, args.feature_version)
    print(
        json.dumps(
            {
                "db_path": args.db_path,
                "start_date": args.start_date,
                "end_date": args.end_date,
                "feature_version": args.feature_version,
                "row_count": row_count,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
