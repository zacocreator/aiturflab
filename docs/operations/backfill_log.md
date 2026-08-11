# Backfill Log

## 2026-07-08 Raw/Core MVP Rebuild

### Target

- DB: `E:\jravan\jravan_mvp_test.db`
- Cache: `E:\jravan\cache_mvp_test`
- Scope: Raw/Core MVP only
- Dataspecs: `RACE`, `DIFN`
- Period: `2016-01-01` to `2024-12-31`

### Execution

1. Recreated `jravan_mvp_test.db` and `cache_mvp_test`
2. Ran `init-db`
3. Ran `RACE` historical backfill in stable blocks
   - `2016-01-01` to `2019-12-31`
   - `2020-01-01` to `2022-12-31`
   - `2023-01-01` to `2023-12-31`
   - `2024-01-01` to `2024-12-31`
   - `option=3`
4. Ran `DIFN` historical backfill
   - `2016-01-01` to `2024-12-31`
   - `option=3`

### Notes

- A broad `sync-range` run with `366` day chunks caused date drift between chunks and was not used for the final rebuild.
- `DIFN` initially allowed race-related records to leak into `RACE` tables. The batch filter was tightened so `DIFN` only persists `horses` and `pedigree_ancestors`.

### Final Counts

| Table | Rows |
|---|---:|
| races | 50,811 |
| entries | 630,941 |
| results | 630,941 |
| payouts | 248,730 |
| race_laps | 245,298 |
| race_pace_metrics | 50,811 |
| horses | 226,096 |
| pedigree_ancestors | 2,987,712 |

### Range And Coverage

- `races` date range: `2016-01-01` to `2024-12-28`
- Future races (`>= 2025-01-01`): `0`
- `horse_id` coverage from `entries/results` into `horses`: `65,706 / 65,706` (`100.0%`)
- `results.finish_time` present: `630,941 / 630,941` (`100.0%`)
- `results.last3f` present: `433,773 / 630,941` (`68.8%`)
- `payouts` race coverage: `31,093 / 50,811` (`61.2%`)
- `race_laps` race coverage: `29,955 / 50,811` (`58.9%`)
- `race_pace_metrics` race coverage: `50,811 / 50,811` (`100.0%`)

### Integrity Checks

- `entries` without parent `races`: `0`
- `results` without parent `races`: `0`
- `(race_id, horse_id)` in `entries` but not `results`: `0`
- `(race_id, horse_id)` in `results` but not `entries`: `0`
- `field_size` mismatch races: `4,408`
- `field_size` mismatch races with gap `>= 3`: `688`

### Yearly Counts

| Year | races | entries | results |
|---|---:|---:|---:|
| 2016 | 6,352 | 78,615 | 78,615 |
| 2017 | 6,333 | 77,499 | 77,499 |
| 2018 | 6,084 | 75,078 | 75,078 |
| 2019 | 5,166 | 64,903 | 64,903 |
| 2020 | 6,242 | 76,571 | 76,571 |
| 2021 | 5,901 | 72,790 | 72,790 |
| 2022 | 4,934 | 61,975 | 61,975 |
| 2023 | 4,959 | 62,718 | 62,718 |
| 2024 | 4,840 | 60,792 | 60,792 |

### Checkpoint

- `checkpoints`: `sync / 2026-07-08 04:35:53.3487602 UTC`

## 2026-07-08 2025+ Update And Time Index Refresh

### Snapshot

- Backup before update:
  - `E:\jravan\jravan_mvp_2016_2024_race_difn_before_2025_update.db`
- Snapshot after update:
  - `E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db`

### Target

- DB: `E:\jravan\jravan_mvp_2016_2024_race_difn.db`
- Scope:
  - `RACE` update for `2025-01-01` to `2026-07-08`
  - quality check
  - full `Time Index` regeneration for `2016-01-01` to `2026-07-08`

### Execution

1. Backed up the current DB
2. Ran `RACE` update in two blocks
   - `2025-01-01` to `2025-12-31`
   - `2026-01-01` to `2026-07-08`
3. Ran `db-summary`
4. Checked integrity and `horse_id` coverage
5. Skipped `DIFN` update because `horse_id` coverage remained `100%`
6. Regenerated `Time Index` for `2016-01-01` to `2026-07-08`

### RACE Update Result

| Table | Rows |
|---|---:|
| races | 57,708 |
| entries | 721,124 |
| results | 721,124 |
| payouts | 290,707 |
| race_laps | 287,129 |
| race_pace_metrics | 57,708 |
| horses | 227,592 |

- `races` date range: `2016-01-01` to `2026-07-05`
- `2025`: `races 4,735 / entries 60,956 / results 60,956`
- `2026`: `races 2,162 / entries 29,227 / results 29,227`
- `entries` orphan races: `0`
- `results` orphan races: `0`
- `entries minus results`: `0`
- `results minus entries`: `0`
- `horse_id` coverage into `horses`: `74,264 / 74,264`
- `RACE` update elapsed: `954.28s`

### Time Index Refresh Result

- feature version: `feature_v0.1.0`
- `result_time_index_scores`: `721,124`
- `time_index_baselines`: `3,341`
- `time_index_score` min / max / avg: `22.0 / 108.0 / 60.48`
- `time_index_score >= 100`: `54`
- `time_index_score >= 110`: `0`
- baseline not found: `655`
- `Time Index` regeneration elapsed: `57.42s`

## 2026-07-09 Workout Backfill Start: SLOP / WOOD 2026

### Target

- config: `E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\appsettings.workout_backfill.json`
- cache: `E:\jravan\cache_workout_backfill`
- db: `E:\jravan\jravan_workout_backfill.db`
- dataspec:
  - `SLOP`
  - `WOOD`
- option: `3`
- range: `2026-01-01` to `2026-07-09`
- chunk-days: `31`

### Execution

1. created dedicated cache / DB config for workout broad backfill
2. ran `init-db` for the dedicated DB
3. confirmed `probe-jvopen` for both `SLOP` and `WOOD`
4. ran `sync-range` for `SLOP` 2026
5. ran `sync-range` for `WOOD` 2026
6. ran `db-summary` and `inspect_workouts.py`

### Probe Result

- `SLOP`: `rc=0`, `read_count=24`, `download_count=24`, `last_file=20260709093059`
- `WOOD`: `rc=0`, `read_count=21`, `download_count=21`, `last_file=20260709093059`

### Raw Workout Result

| Table | Rows |
|---|---:|
| workouts | 339,849 |
| checkpoints | 1 |

By `training_type`:

- `HANRO`: `261,767`
- `WOOD`: `78,082`

Date range:

- `training_date_min`: `2026-01-02`
- `training_date_max`: `2026-07-09`

Distinct horses:

- `horse_id_count`: `10,230`

### Data Notes

- DB save values remain `HANRO / WOOD`
- `HANRO` rows only have meaningful `total_4f / total_3f / total_2f`
- `WOOD` rows have `total_9f` down to `total_2f`
- `lap_3f / lap_2f / lap_1f` are fully populated in both groups
- this DB is acquisition-only at this stage and does not yet contain `races / entries / results`

### Checkpoint

- `checkpoints`: `sync / 2026-07-09 04:15:53.9029696`

### Next

- decide whether to merge `workouts` into the main snapshot DB
- generate or rebuild `runner_feature_workout` for 2026 races after merge
- extend backfill to `2025`, then `2024`, then `2021-2023`

## 2026-07-09 Workout Broad Backfill: 2016-2026 One-Chunk Run

### Reason

- monthly or 31-day chunks caused repeated setup dialog interaction
- `option=4` did not eliminate dialogs, but reducing `JVOpen` calls to one large chunk per dataspec reduced the number of clicks

### Target

- config: `E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\appsettings.workout_backfill.json`
- cache: `E:\jravan\cache_workout_backfill`
- db: `E:\jravan\jravan_workout_backfill.db`
- dataspec:
  - `SLOP`
  - `WOOD`
- option: `4`
- range: `2016-01-01` to `2026-07-09`
- chunk-days: `5000`

### Execution

1. ran `SLOP` as one large `sync-range` chunk
2. ran `WOOD` as one large `sync-range` chunk
3. checked `db-summary`
4. checked per-`training_type` min/max dates and counts

### Result

| Table | Rows |
|---|---:|
| workouts | 5,732,323 |
| checkpoints | 1 |

By `training_type`:

- `HANRO`
  - rows: `4,980,452`
  - min date: `2016-01-02`
  - max date: `2026-07-09`
  - distinct horses: `58,400`
- `WOOD`
  - rows: `751,871`
  - min date: `2021-07-27`
  - max date: `2026-07-09`
  - distinct horses: `28,914`

### Run Time

- `SLOP`: about `47m 24s`
- `WOOD`: about `6m 50s`

### Notes

- `option=4` was accepted by JV-Link, but dialogs still appeared
- reducing the process to one large chunk per dataspec was effective for reducing repeated clicks
- `inspect_workouts.py` timed out on the full `5.7M` row workout DB and should be optimized before using it as the default broad-backfill inspection tool
- `WOOD` currently appears to start from `2021-07-27` in this dataset, which should be treated as an observed coverage boundary until the JV-Link side is confirmed further

### Next

- merge `workouts` into the main snapshot DB
- generate `runner_feature_workout` for 2026 races on the main DB
- confirm 2026 coverage with `summarize_runner_feature_workout.py`
- then decide whether to widen workout feature generation to earlier years
