TIME_INDEX_BASELINES_DDL = """
CREATE TABLE IF NOT EXISTS time_index_baselines (
  baseline_id TEXT PRIMARY KEY,
  condition_key TEXT NOT NULL,
  match_level TEXT NOT NULL,
  course_name TEXT NOT NULL,
  surface TEXT NOT NULL,
  distance INTEGER NOT NULL,
  track_condition TEXT NULL,
  race_class TEXT NULL,
  baseline_seconds REAL NOT NULL,
  sample_count INTEGER NOT NULL,
  from_date TEXT NULL,
  to_date TEXT NULL,
  confidence REAL NULL,
  feature_version TEXT NOT NULL,
  computed_at TEXT NOT NULL,
  UNIQUE (condition_key, match_level, from_date, to_date, feature_version)
);
"""


RESULT_TIME_INDEX_SCORES_DDL = """
CREATE TABLE IF NOT EXISTS result_time_index_scores (
  race_id TEXT NOT NULL,
  horse_id TEXT NOT NULL,
  baseline_id TEXT NULL,
  finish_seconds REAL NULL,
  baseline_seconds REAL NULL,
  base_time_score REAL NULL,
  margin_score REAL NULL,
  final_3f_score REAL NULL,
  race_level_score REAL NULL,
  time_index_score REAL NULL,
  time_index_confidence REAL NULL,
  feature_version TEXT NOT NULL,
  computed_at TEXT NOT NULL,
  PRIMARY KEY (race_id, horse_id, feature_version)
);
"""


TIME_INDEX_INDEXES_DDL = [
    "CREATE INDEX IF NOT EXISTS idx_time_index_baselines_lookup ON time_index_baselines (match_level, condition_key, from_date, to_date, feature_version);",
    "CREATE INDEX IF NOT EXISTS idx_result_time_index_scores_race ON result_time_index_scores (race_id, feature_version);",
    "CREATE INDEX IF NOT EXISTS idx_result_time_index_scores_horse ON result_time_index_scores (horse_id, feature_version);",
]


RUNNER_FEATURE_TIME_INDEX_DDL = """
CREATE TABLE IF NOT EXISTS runner_feature_time_index (
  race_id TEXT NOT NULL,
  horse_id TEXT NOT NULL,
  recent_n_runs INTEGER NOT NULL,
  recent_3_mean REAL NULL,
  recent_5_mean REAL NULL,
  recent_5_max REAL NULL,
  recent_5_min REAL NULL,
  last_time_index_score REAL NULL,
  time_index_trend REAL NULL,
  days_since_last_race INTEGER NULL,
  same_course_mean REAL NULL,
  same_distance_mean REAL NULL,
  same_surface_mean REAL NULL,
  feature_confidence REAL NOT NULL,
  feature_version TEXT NOT NULL,
  computed_at TEXT NOT NULL,
  PRIMARY KEY (race_id, horse_id, feature_version)
);
"""


RUNNER_FEATURE_TIME_INDEX_INDEXES_DDL = [
    "CREATE INDEX IF NOT EXISTS idx_runner_feature_time_index_race ON runner_feature_time_index (race_id, feature_version);",
    "CREATE INDEX IF NOT EXISTS idx_runner_feature_time_index_horse ON runner_feature_time_index (horse_id, feature_version);",
]
