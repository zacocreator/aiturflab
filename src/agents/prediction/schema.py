PREDICTION_RUNS_DDL = """
CREATE TABLE IF NOT EXISTS prediction_runs (
  prediction_run_id TEXT PRIMARY KEY,
  race_id TEXT NULL,
  prediction_version TEXT NOT NULL,
  feature_version TEXT NULL,
  run_mode TEXT NULL,
  status TEXT NOT NULL,
  started_at TEXT NULL,
  finished_at TEXT NULL,
  error_message TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
"""


PREDICTION_AGENTS_DDL = """
CREATE TABLE IF NOT EXISTS prediction_agents (
  agent_id TEXT PRIMARY KEY,
  agent_name TEXT NOT NULL,
  agent_type TEXT NOT NULL,
  description TEXT NULL,
  enabled INTEGER NOT NULL,
  display_order INTEGER NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
"""


AGENT_SCORES_DDL = """
CREATE TABLE IF NOT EXISTS agent_scores (
  prediction_run_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  horse_id TEXT NOT NULL,
  agent_id TEXT NOT NULL,
  raw_score REAL NULL,
  normalized_score REAL NULL,
  rank INTEGER NULL,
  confidence REAL NULL,
  score_version TEXT NULL,
  feature_version TEXT NULL,
  generated_at TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (prediction_run_id, race_id, horse_id, agent_id)
);
"""


AGENT_PREDICTIONS_DDL = """
CREATE TABLE IF NOT EXISTS agent_predictions (
  prediction_run_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  horse_id TEXT NOT NULL,
  agent_id TEXT NOT NULL,
  mark TEXT NULL,
  predicted_rank INTEGER NULL,
  evaluation_summary TEXT NULL,
  metadata_json TEXT NULL,
  positive_reasons TEXT NULL,
  negative_reasons TEXT NULL,
  recommended_flag INTEGER NULL,
  hidden_pick_flag INTEGER NULL,
  eliminate_flag INTEGER NULL,
  confidence REAL NULL,
  prediction_version TEXT NOT NULL,
  feature_version TEXT NULL,
  generated_at TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (prediction_run_id, race_id, horse_id, agent_id)
);
"""

BET_SUGGESTIONS_DDL = """
CREATE TABLE IF NOT EXISTS bet_suggestions (
  bet_suggestion_id TEXT PRIMARY KEY,
  prediction_run_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  agent_id TEXT NOT NULL,
  bet_type TEXT NOT NULL,
  selection_key TEXT NOT NULL,
  stake_unit INTEGER NOT NULL,
  confidence REAL NULL,
  reason TEXT NULL,
  odds_reference_status TEXT NOT NULL,
  odds_captured_at TEXT NULL,
  odds REAL NULL,
  odds_min REAL NULL,
  odds_max REAL NULL,
  expected_return_note TEXT NULL,
  metadata_json TEXT NULL,
  prediction_version TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
"""


PREDICTION_INDEXES_DDL = [
    "CREATE INDEX IF NOT EXISTS idx_prediction_runs_version ON prediction_runs (prediction_version, status);",
    "CREATE INDEX IF NOT EXISTS idx_agent_scores_race_agent ON agent_scores (race_id, agent_id, rank);",
    "CREATE INDEX IF NOT EXISTS idx_agent_scores_horse ON agent_scores (horse_id);",
    "CREATE INDEX IF NOT EXISTS idx_agent_predictions_race_agent ON agent_predictions (race_id, agent_id, mark);",
    "CREATE INDEX IF NOT EXISTS idx_agent_predictions_horse ON agent_predictions (horse_id);",
    "CREATE INDEX IF NOT EXISTS idx_bet_suggestions_run_race_agent ON bet_suggestions (prediction_run_id, race_id, agent_id);",
    "CREATE INDEX IF NOT EXISTS idx_bet_suggestions_race_type ON bet_suggestions (race_id, bet_type);",
]


def ensure_prediction_schema(connection) -> None:
    connection.execute(PREDICTION_RUNS_DDL)
    connection.execute(PREDICTION_AGENTS_DDL)
    connection.execute(AGENT_SCORES_DDL)
    connection.execute(AGENT_PREDICTIONS_DDL)
    connection.execute(BET_SUGGESTIONS_DDL)
    for ddl in PREDICTION_INDEXES_DDL:
        connection.execute(ddl)


def ensure_bet_suggestion_schema(connection) -> None:
    connection.execute(BET_SUGGESTIONS_DDL)
    for ddl in PREDICTION_INDEXES_DDL:
        connection.execute(ddl)
