RUNNER_FEATURE_PACE_DDL = """
CREATE TABLE IF NOT EXISTS runner_feature_pace (
  race_id TEXT NOT NULL,
  horse_id TEXT NOT NULL,
  recent_pace_delta REAL NULL,
  recent_pace_delta_3r_mean REAL NULL,
  recent_pace_delta_5r_mean REAL NULL,
  pace_fit_fast_score REAL NULL,
  pace_fit_slow_score REAL NULL,
  preferred_pace_type TEXT NULL,
  expected_pace_type TEXT NULL,
  pace_match_score REAL NULL,
  running_style_proxy TEXT NULL,
  front_pressure REAL NULL,
  style_advantage_score REAL NULL,
  valid_pace_run_count INTEGER NOT NULL,
  valid_style_run_count INTEGER NOT NULL,
  pace_feature_confidence REAL NOT NULL,
  feature_version TEXT NOT NULL,
  feature_run_id TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (race_id, horse_id, feature_version)
);
"""


RUNNER_FEATURE_PACE_INDEXES_DDL = [
    "CREATE INDEX IF NOT EXISTS idx_runner_feature_pace_race ON runner_feature_pace (race_id);",
    "CREATE INDEX IF NOT EXISTS idx_runner_feature_pace_horse ON runner_feature_pace (horse_id);",
    "CREATE INDEX IF NOT EXISTS idx_runner_feature_pace_version ON runner_feature_pace (feature_version);",
]
