RUNNER_FEATURE_CONDITION_DDL = """
CREATE TABLE IF NOT EXISTS runner_feature_condition (
  race_id TEXT NOT NULL,
  horse_id TEXT NOT NULL,
  distance_fit_score REAL NULL,
  course_fit_score REAL NULL,
  surface_fit_score REAL NULL,
  going_fit_score REAL NULL,
  rotation_fit_score REAL NULL,
  same_condition_runs INTEGER NOT NULL,
  similar_condition_runs INTEGER NOT NULL,
  same_condition_place_rate REAL NULL,
  condition_feature_confidence REAL NOT NULL,
  feature_version TEXT NOT NULL,
  feature_run_id TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (race_id, horse_id, feature_version)
);
"""


RUNNER_FEATURE_CONDITION_INDEXES_DDL = [
    "CREATE INDEX IF NOT EXISTS idx_runner_feature_condition_race ON runner_feature_condition (race_id);",
    "CREATE INDEX IF NOT EXISTS idx_runner_feature_condition_horse ON runner_feature_condition (horse_id);",
    "CREATE INDEX IF NOT EXISTS idx_runner_feature_condition_version ON runner_feature_condition (feature_version);",
]
