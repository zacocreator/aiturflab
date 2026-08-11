CREATE TABLE IF NOT EXISTS races (
  race_id TEXT PRIMARY KEY,
  date TEXT NOT NULL,
  course_code TEXT NOT NULL,
  course_name TEXT NOT NULL,
  race_no INTEGER NOT NULL,
  race_name TEXT NOT NULL,
  distance INTEGER NOT NULL,
  surface TEXT NOT NULL,
  turn TEXT NOT NULL,
  weather TEXT NOT NULL,
  track_condition TEXT NOT NULL,
  class_name TEXT NOT NULL,
  post_time TEXT NULL,
  field_size INTEGER NOT NULL,
  fetched_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS race_laps (
  race_id TEXT NOT NULL,
  lap_index INTEGER NOT NULL,
  lap_time REAL NOT NULL,
  fetched_at TEXT NOT NULL,
  PRIMARY KEY (race_id, lap_index)
);

CREATE TABLE IF NOT EXISTS race_pace_metrics (
  race_id TEXT PRIMARY KEY,
  first3f REAL NULL,
  first4f REAL NULL,
  last3f REAL NULL,
  last4f REAL NULL,
  fetched_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS horses (
  horse_id TEXT PRIMARY KEY,
  horse_name TEXT NOT NULL,
  sex TEXT NOT NULL,
  birth_year INTEGER NULL,
  trainer_name TEXT NULL,
  owner_name TEXT NULL,
  breeder_name TEXT NULL,
  sire_name TEXT NULL,
  dam_name TEXT NULL,
  damsire_name TEXT NULL,
  fetched_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pedigree_ancestors (
  horse_id TEXT NOT NULL,
  ancestor_index INTEGER NOT NULL,
  ancestor_registration_number TEXT NULL,
  ancestor_name TEXT NULL,
  fetched_at TEXT NOT NULL,
  PRIMARY KEY (horse_id, ancestor_index)
);

CREATE TABLE IF NOT EXISTS entries (
  race_id TEXT NOT NULL,
  horse_id TEXT NOT NULL,
  frame_no INTEGER NOT NULL,
  horse_no INTEGER NOT NULL,
  jockey_name TEXT NOT NULL,
  jockey_code TEXT NULL,
  trainer_name TEXT NULL,
  trainer_code TEXT NULL,
  age INTEGER NULL,
  sex_code TEXT NULL,
  carried_weight REAL NOT NULL,
  body_weight INTEGER NULL,
  body_weight_diff INTEGER NULL,
  apprentice_code TEXT NULL,
  blinkers TEXT NULL,
  running_style_code TEXT NULL,
  mining_prediction_time TEXT NULL,
  mining_prediction_rank INTEGER NULL,
  mining_prediction_confidence_plus REAL NULL,
  mining_prediction_confidence_minus REAL NULL,
  status TEXT NOT NULL,
  fetched_at TEXT NOT NULL,
  PRIMARY KEY (race_id, horse_id)
);

CREATE TABLE IF NOT EXISTS racecard_snapshots (
  snapshot_id TEXT PRIMARY KEY,
  race_id TEXT NOT NULL,
  source_dataspec TEXT NOT NULL,
  source_record_types TEXT NULL,
  captured_at TEXT NOT NULL,
  jv_from_time TEXT NULL,
  jv_option INTEGER NULL,
  status TEXT NOT NULL,
  entry_count INTEGER NOT NULL DEFAULT 0,
  note TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS racecard_entries (
  snapshot_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  horse_id TEXT NOT NULL,
  frame_no INTEGER NULL,
  horse_no INTEGER NOT NULL,
  horse_name TEXT NULL,
  jockey_name TEXT NULL,
  jockey_code TEXT NULL,
  trainer_name TEXT NULL,
  trainer_code TEXT NULL,
  age INTEGER NULL,
  sex_code TEXT NULL,
  carried_weight REAL NULL,
  apprentice_code TEXT NULL,
  blinkers TEXT NULL,
  running_style_code TEXT NULL,
  entry_status TEXT NOT NULL DEFAULT 'entered',
  raw_status TEXT NULL,
  mining_prediction_time TEXT NULL,
  mining_prediction_rank INTEGER NULL,
  mining_prediction_confidence_plus REAL NULL,
  mining_prediction_confidence_minus REAL NULL,
  source_fetched_at TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (snapshot_id, horse_id)
);

CREATE TABLE IF NOT EXISTS results (
  race_id TEXT NOT NULL,
  horse_id TEXT NOT NULL,
  finish_position INTEGER NULL,
  finish_time TEXT NULL,
  margin REAL NULL,
  corner_order TEXT NULL,
  last3f REAL NULL,
  popularity INTEGER NULL,
  win_odds REAL NULL,
  payout_status TEXT NOT NULL,
  fetched_at TEXT NOT NULL,
  PRIMARY KEY (race_id, horse_id)
);

CREATE TABLE IF NOT EXISTS body_weights (
  race_id TEXT NOT NULL,
  horse_id TEXT NULL,
  horse_no INTEGER NOT NULL,
  horse_name TEXT NULL,
  body_weight INTEGER NOT NULL,
  body_weight_diff INTEGER NOT NULL,
  fetched_at TEXT NOT NULL,
  PRIMARY KEY (race_id, horse_no)
);

CREATE TABLE IF NOT EXISTS workouts (
  training_type TEXT NOT NULL,
  horse_id TEXT NOT NULL,
  training_date TEXT NOT NULL,
  training_time TEXT NULL,
  training_center TEXT NULL,
  course TEXT NULL,
  course_around TEXT NULL,
  total_10f REAL NULL,
  lap_10f REAL NULL,
  total_9f REAL NULL,
  lap_9f REAL NULL,
  total_8f REAL NULL,
  lap_8f REAL NULL,
  total_7f REAL NULL,
  lap_7f REAL NULL,
  total_6f REAL NULL,
  lap_6f REAL NULL,
  total_5f REAL NULL,
  lap_5f REAL NULL,
  total_4f REAL NULL,
  lap_4f REAL NULL,
  total_3f REAL NULL,
  lap_3f REAL NULL,
  total_2f REAL NULL,
  lap_2f REAL NULL,
  lap_1f REAL NULL,
  fetched_at TEXT NOT NULL,
  PRIMARY KEY (training_type, horse_id, training_date, training_time)
);

CREATE TABLE IF NOT EXISTS checkpoints (
  job_name TEXT PRIMARY KEY,
  last_success_at TEXT NULL,
  last_cursor TEXT NULL,
  last_race_date TEXT NULL
);

CREATE TABLE IF NOT EXISTS payouts (
  bet_type TEXT NOT NULL,
  race_id TEXT NOT NULL,
  selection_key TEXT NOT NULL,
  payout INTEGER NOT NULL,
  fetched_at TEXT NOT NULL,
  PRIMARY KEY (bet_type, race_id, selection_key)
);

CREATE TABLE IF NOT EXISTS odds_snapshots (
  bet_type TEXT NOT NULL,
  race_id TEXT NOT NULL,
  selection_key TEXT NOT NULL,
  horse_id TEXT NULL,
  horse_id_1 TEXT NULL,
  horse_id_2 TEXT NULL,
  horse_id_3 TEXT NULL,
  win_odds REAL NULL,
  place_odds_min REAL NULL,
  place_odds_max REAL NULL,
  odds REAL NULL,
  captured_at TEXT NOT NULL,
  PRIMARY KEY (bet_type, race_id, selection_key, captured_at)
);

CREATE TABLE IF NOT EXISTS quick_result_snapshots (
  quick_result_snapshot_id TEXT PRIMARY KEY,
  race_id TEXT NOT NULL,
  source_name TEXT NOT NULL,
  source_url TEXT NULL,
  captured_at TEXT NOT NULL,
  status TEXT NOT NULL,
  note TEXT NULL,
  raw_payload_json TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS quick_result_runners (
  quick_result_snapshot_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  horse_id TEXT NULL,
  horse_no INTEGER NULL,
  horse_name TEXT NULL,
  finish_position INTEGER NULL,
  finish_position_raw TEXT NULL,
  popularity INTEGER NULL,
  win_odds REAL NULL,
  status TEXT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (quick_result_snapshot_id, race_id, horse_no)
);

CREATE TABLE IF NOT EXISTS quick_result_payouts (
  quick_result_snapshot_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  bet_type TEXT NOT NULL,
  selection_key TEXT NOT NULL,
  payout INTEGER NULL,
  popularity INTEGER NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (quick_result_snapshot_id, race_id, bet_type, selection_key)
);

CREATE TABLE IF NOT EXISTS quick_validation_runs (
  quick_validation_run_id TEXT PRIMARY KEY,
  prediction_run_id TEXT NOT NULL,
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

CREATE TABLE IF NOT EXISTS quick_validation_results (
  quick_validation_run_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  prediction_run_id TEXT NOT NULL,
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

CREATE INDEX IF NOT EXISTS idx_workouts_horse_date
  ON workouts (horse_id, training_date);

CREATE INDEX IF NOT EXISTS idx_race_laps_race
  ON race_laps (race_id, lap_index);

CREATE INDEX IF NOT EXISTS idx_racecard_snapshots_race
  ON racecard_snapshots (race_id, captured_at);

CREATE INDEX IF NOT EXISTS idx_racecard_snapshots_status
  ON racecard_snapshots (status, captured_at);

CREATE INDEX IF NOT EXISTS idx_racecard_entries_race
  ON racecard_entries (race_id, horse_no);

CREATE INDEX IF NOT EXISTS idx_racecard_entries_horse
  ON racecard_entries (horse_id);

CREATE INDEX IF NOT EXISTS idx_odds_snapshots_race_captured
  ON odds_snapshots (race_id, captured_at);

CREATE INDEX IF NOT EXISTS idx_odds_snapshots_bet_race
  ON odds_snapshots (bet_type, race_id);

CREATE INDEX IF NOT EXISTS idx_quick_result_snapshots_race
  ON quick_result_snapshots (race_id, captured_at);

CREATE INDEX IF NOT EXISTS idx_quick_result_runners_race
  ON quick_result_runners (race_id, finish_position);

CREATE INDEX IF NOT EXISTS idx_quick_result_payouts_race
  ON quick_result_payouts (race_id, bet_type);

CREATE INDEX IF NOT EXISTS idx_quick_validation_runs_prediction_run
  ON quick_validation_runs (prediction_run_id);

CREATE INDEX IF NOT EXISTS idx_quick_validation_runs_race
  ON quick_validation_runs (race_id);

CREATE INDEX IF NOT EXISTS idx_quick_validation_results_race
  ON quick_validation_results (race_id);
