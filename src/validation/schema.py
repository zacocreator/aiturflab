from __future__ import annotations

from typing import Any


VALIDATION_RUNS_DDL = """
CREATE TABLE IF NOT EXISTS validation_runs (
  validation_run_id TEXT PRIMARY KEY,
  prediction_run_id TEXT NOT NULL,
  validation_version TEXT NOT NULL,
  target_prediction_version TEXT NULL,
  target_feature_version TEXT NULL,
  run_mode TEXT NULL,
  status TEXT NOT NULL,
  started_at TEXT NULL,
  finished_at TEXT NULL,
  error_message TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
"""


VALIDATION_RACE_RESULTS_DDL = """
CREATE TABLE IF NOT EXISTS validation_race_results (
  validation_run_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  prediction_run_id TEXT NOT NULL,
  agent_id TEXT NOT NULL,
  top_pick_horse_id TEXT NULL,
  top_pick_finish_position INTEGER NULL,
  top_pick_hit_win INTEGER NULL,
  top_pick_hit_place INTEGER NULL,
  marks_hit_summary TEXT NULL,
  total_stake INTEGER NULL,
  total_payout INTEGER NULL,
  return_rate REAL NULL,
  result_summary TEXT NULL,
  validation_comment TEXT NULL,
  validation_version TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (validation_run_id, race_id, agent_id)
);
"""


VALIDATION_HORSE_RESULTS_DDL = """
CREATE TABLE IF NOT EXISTS validation_horse_results (
  validation_run_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  prediction_run_id TEXT NOT NULL,
  agent_id TEXT NOT NULL,
  horse_id TEXT NOT NULL,
  mark TEXT NULL,
  predicted_rank INTEGER NULL,
  actual_finish_position INTEGER NULL,
  popularity INTEGER NULL,
  win_odds REAL NULL,
  hit_win INTEGER NULL,
  hit_place INTEGER NULL,
  evaluation_result TEXT NULL,
  validation_version TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (validation_run_id, race_id, agent_id, horse_id)
);
"""


VALIDATION_INDEXES_DDL = [
    "CREATE INDEX IF NOT EXISTS idx_validation_runs_prediction_run ON validation_runs (prediction_run_id);",
    "CREATE INDEX IF NOT EXISTS idx_validation_runs_status ON validation_runs (status);",
    "CREATE INDEX IF NOT EXISTS idx_validation_race_results_race ON validation_race_results (race_id);",
    "CREATE INDEX IF NOT EXISTS idx_validation_race_results_prediction_run ON validation_race_results (prediction_run_id);",
    "CREATE INDEX IF NOT EXISTS idx_validation_race_results_agent ON validation_race_results (agent_id);",
    "CREATE INDEX IF NOT EXISTS idx_validation_horse_results_race_horse ON validation_horse_results (race_id, horse_id);",
    "CREATE INDEX IF NOT EXISTS idx_validation_horse_results_agent ON validation_horse_results (agent_id);",
    "CREATE INDEX IF NOT EXISTS idx_validation_horse_results_mark ON validation_horse_results (mark);",
    "CREATE INDEX IF NOT EXISTS idx_validation_horse_results_eval ON validation_horse_results (evaluation_result);",
]

QUICK_VALIDATION_RUNS_DDL = """
CREATE TABLE IF NOT EXISTS quick_validation_runs (
  quick_validation_run_id TEXT PRIMARY KEY,
  prediction_run_id TEXT NOT NULL,
  agent_id TEXT NULL,
  quick_result_snapshot_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  validation_version TEXT NOT NULL,
  status TEXT NOT NULL,
  started_at TEXT NULL,
  finished_at TEXT NULL,
  error_message TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
"""


QUICK_VALIDATION_RESULTS_DDL = """
CREATE TABLE IF NOT EXISTS quick_validation_results (
  quick_validation_run_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  prediction_run_id TEXT NOT NULL,
  agent_id TEXT NULL,
  quick_result_snapshot_id TEXT NOT NULL,
  top_pick_horse_id TEXT NULL,
  top_pick_finish_position INTEGER NULL,
  top_pick_win INTEGER NULL,
  top_pick_place INTEGER NULL,
  marked_horses_in_top3 INTEGER NULL,
  winner_mark TEXT NULL,
  marks_hit_summary_json TEXT NULL,
  quick_review_summary TEXT NULL,
  validation_version TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (quick_validation_run_id, race_id)
);
"""


QUICK_VALIDATION_INDEXES_DDL = [
    "CREATE INDEX IF NOT EXISTS idx_quick_validation_runs_prediction_run ON quick_validation_runs (prediction_run_id);",
    "CREATE INDEX IF NOT EXISTS idx_quick_validation_runs_race ON quick_validation_runs (race_id);",
    "CREATE INDEX IF NOT EXISTS idx_quick_validation_runs_status ON quick_validation_runs (status);",
    "CREATE INDEX IF NOT EXISTS idx_quick_validation_results_race ON quick_validation_results (race_id);",
    "CREATE INDEX IF NOT EXISTS idx_quick_validation_results_prediction_run ON quick_validation_results (prediction_run_id);",
]


def ensure_validation_schema(connection: Any) -> None:
    connection.execute(VALIDATION_RUNS_DDL)
    connection.execute(VALIDATION_RACE_RESULTS_DDL)
    connection.execute(VALIDATION_HORSE_RESULTS_DDL)
    for ddl in VALIDATION_INDEXES_DDL:
        connection.execute(ddl)


def ensure_quick_validation_schema(connection: Any) -> None:
    connection.execute(QUICK_VALIDATION_RUNS_DDL)
    connection.execute(QUICK_VALIDATION_RESULTS_DDL)
    _ensure_column(connection, "quick_validation_runs", "agent_id", "TEXT NULL")
    _ensure_column(connection, "quick_validation_results", "agent_id", "TEXT NULL")
    for ddl in QUICK_VALIDATION_INDEXES_DDL:
        connection.execute(ddl)


def _ensure_column(connection: Any, table_name: str, column_name: str, column_definition: str) -> None:
    columns = {row["name"] for row in connection.execute(f"PRAGMA table_info({table_name})").fetchall()}
    if column_name not in columns:
        connection.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_definition}")
