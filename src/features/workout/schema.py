RUNNER_FEATURE_WORKOUT_DDL = """
CREATE TABLE IF NOT EXISTS runner_feature_workout (
  race_id TEXT NOT NULL,
  horse_id TEXT NOT NULL,
  latest_workout_date TEXT NULL,
  days_since_latest_workout INTEGER NULL,
  workout_count_7d INTEGER NOT NULL,
  workout_count_14d INTEGER NOT NULL,
  workout_count_30d INTEGER NOT NULL,
  latest_course_type TEXT NULL,
  latest_distance INTEGER NULL,
  latest_time REAL NULL,
  latest_last_3f REAL NULL,
  latest_last_1f REAL NULL,
  best_time_30d REAL NULL,
  avg_time_30d REAL NULL,
  workout_intensity_score REAL NULL,
  workout_freshness_score REAL NULL,
  workout_feature_confidence REAL NOT NULL,
  workout_comment TEXT NULL,
  feature_version TEXT NOT NULL,
  feature_run_id TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (race_id, horse_id, feature_version)
);
"""


RUNNER_FEATURE_WORKOUT_INDEXES_DDL = [
    "CREATE INDEX IF NOT EXISTS idx_runner_feature_workout_horse ON runner_feature_workout (horse_id);",
    "CREATE INDEX IF NOT EXISTS idx_runner_feature_workout_race ON runner_feature_workout (race_id);",
    "CREATE INDEX IF NOT EXISTS idx_runner_feature_workout_version ON runner_feature_workout (feature_version);",
]
