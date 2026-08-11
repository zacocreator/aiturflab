RUNNER_FEATURE_PEDIGREE_DDL = """
CREATE TABLE IF NOT EXISTS runner_feature_pedigree (
  race_id TEXT NOT NULL,
  horse_id TEXT NOT NULL,
  sire_id TEXT NULL,
  sire_name TEXT NULL,
  broodmare_sire_id TEXT NULL,
  broodmare_sire_name TEXT NULL,
  sire_distance_fit_score REAL NULL,
  sire_surface_fit_score REAL NULL,
  sire_course_fit_score REAL NULL,
  bms_distance_fit_score REAL NULL,
  bms_surface_fit_score REAL NULL,
  pedigree_condition_score REAL NULL,
  sire_sample_count INTEGER NOT NULL,
  bms_sample_count INTEGER NOT NULL,
  similar_pedigree_runs INTEGER NOT NULL,
  pedigree_feature_confidence REAL NOT NULL,
  feature_version TEXT NOT NULL,
  feature_run_id TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (race_id, horse_id, feature_version)
);
"""


RUNNER_FEATURE_PEDIGREE_INDEXES_DDL = [
    "CREATE INDEX IF NOT EXISTS idx_runner_feature_pedigree_race ON runner_feature_pedigree (race_id);",
    "CREATE INDEX IF NOT EXISTS idx_runner_feature_pedigree_horse ON runner_feature_pedigree (horse_id);",
    "CREATE INDEX IF NOT EXISTS idx_runner_feature_pedigree_version ON runner_feature_pedigree (feature_version);",
    "CREATE INDEX IF NOT EXISTS idx_runner_feature_pedigree_sire ON runner_feature_pedigree (sire_name);",
    "CREATE INDEX IF NOT EXISTS idx_runner_feature_pedigree_bms ON runner_feature_pedigree (broodmare_sire_name);",
]
