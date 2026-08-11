# JV-Link Batch Design

## Prerequisites

- `JRA-VAN Data Lab.` contract is active
- `JRA-VAN SDK` is installed locally in this workspace
- Windows can instantiate the `JV-Link` COM control
- C# handles fetch, normalization, and persistence
- Python reads persisted data only

## Fetch Flow

1. Call `JVInit`
2. Call `JVOpen` for each configured `dataspec`
3. Read records with `JVGets`
4. Detect record type from the first 2 bytes
5. Parse with SDK `JVData_Struct.cs`
6. Normalize into analysis tables
7. `UPSERT` into `SQLite`
8. Export analysis copies
9. Call `JVClose`

## Implemented Record Types

- `RA`: race master for each race
- `SE`: runner-level race data
- `UM`: horse master
- `HC`: hanro workout
- `WH`: body weight announcement
- `WC`: woodchip workout
- `HR`: payouts

## Output Tables

- `races`
- `horses`
- `pedigree_ancestors`
- `entries`
- `results`
- `body_weights`
- `workouts`
- `payouts`
- `checkpoints`

These are the raw / normalized storage tables handled directly by the C# batch layer.  
Planned derived tables such as result-based time indexes are tracked separately in:

- `docs/database-data-inventory.md`

## Project Layout

- `jvlink-batch/src/JvDataBatch/Program.cs`
- `jvlink-batch/src/JvDataBatch/App/BatchRunner.cs`
- `jvlink-batch/src/JvDataBatch/JvLink/Interop/RealJvLinkClient.cs`
- `jvlink-batch/src/JvDataBatch/Normalize/JvRecordParser.cs`
- `jvlink-batch/src/JvDataBatch/Storage/Sqlite/*`
- `jvlink-batch/src/JvDataBatch/Storage/Parquet/*`

## Current Notes

- `RealJvLinkClient` uses late-bound COM activation for `JV-Link`
- SDK `JVData_Struct.cs` is linked directly into the C# project
- `ParquetExportService` is still a temporary export layer and currently writes `CSV`
- Current default sync is `RACE` only
- `odds_snapshots` is not populated by the normal historical sync path. It is populated by the dedicated `sync-odds` realtime path for racecard prediction.
- `payouts` are stored for later Python backtests
- `UM` now also populates `pedigree_ancestors`
- `HC` / `WC` are normalized into `workouts`
- Deep pedigree masters such as breeding-line tables are still not wired yet

## Dataspec Findings

- Spec sheet mapping:
  - `UM` ← `DIFF` / `DIFN`
  - `HC` ← `SLOP`
  - `WC` ← `WOOD`
  - deeper bloodline masters:
    - `HN` / `SK` / `BT` ← `BLOD` / `BLDN`
  - registration / entry supplementation:
    - `UM` / `RA` / `SE` ← `TCOV` / `TCVN`, `RCOV` / `RCVN`
- Confirmed on this machine with `probe-jvopen`:
  - works: `DIFN`, `SLOP`, `WOOD`, `BLDN`, `TCVN`, `RCVN`
  - rejected in this environment: `DIFF`, `BLOD`, `TCOV`, `RCOV`
- Practical interpretation:
  - use `DIFN` for historical horse master pulls
  - use `SLOP` and `WOOD` for workout accumulation
  - use `BLDN` if you later implement `HN` / `SK` / `BT`
  - use `TCVN` / `RCVN` for near-future registration / entry supplementation

## Utility Commands

- `init-db`: create the SQLite schema
- `sync --mode setup`: first-time initialization only when a brand-new JV-Link cache path is introduced
- `sync --mode incremental`: normal day-to-day fetch; use this after the cache path has been initialized
- `sync-range --from ... --to ...`: fetch historical data over a fixed period in smaller chunks
- `sync-entries --from ... --to ...`: capture racecard snapshots into `racecard_snapshots / racecard_entries`
- `sync-odds --race-id ... --dataspec 0B30`: capture realtime odds snapshots via `JVRTOpen`
- `sync-quick-results --race-id ... --dataspec 0B12`: capture realtime post-race quick results into `quick_result_*` without updating Core `results / payouts`
- `db-summary`: show row counts for each SQLite table
- `clear-odds`: delete all historical rows from `odds_snapshots`
- `vacuum-db`: rebuild the SQLite file and reclaim free space
- `export-parquet`: current temporary export command; outputs `CSV` files in the configured export directory

## Recommended Path Layout

- `JvLink:SavePath`: `E:\jravan\cache`
- `Storage:SqlitePath`: `E:\jravan\jravan.db`
- `Storage:ParquetDirectory`: `E:\jravan\parquet`

This keeps the JV-Link cache, SQLite store, and export directory on the same drive and avoids mixing old `C:` cache state with the new `E:` cache state.

## Recommended Operation

1. Use `E:\jravan\cache` as the fixed JV-Link cache path
2. Run `setup` only once if that cache path has never been initialized by JV-Link
3. After initialization, use `sync --mode incremental` for normal operation
4. Use `sync --mode race-day` only for race-day refresh scenarios
5. For backfill such as `2016` onward, use `sync-range` instead of a single long `incremental` request
6. If you want workout data too, use a dataspec that actually returns `HC` / `WC` records in your JV-Link environment

## MVP Data Set For Prediction Agents

For the four-agent prediction design, use this minimum data set first:

- Bloodline agent: `DIFN`
  - stores `UM` into `horses`
  - stores 3-generation ancestry from `UM` into `pedigree_ancestors`
- Time-index agent: `RACE`
  - stores `RA` / `SE` into `races`, `entries`, and `results`
  - provides finish position, finish time, last 3F, margin, surface, distance, course, and condition
- Workout agent: `SLOP,WOOD`
  - stores `HC` / `WC` into `workouts`
- Pace agent: `RACE`
  - uses `SE.corner_order` normalized into `results.corner_order`

Recommended minimum dataspec:

```powershell
RACE,DIFN,SLOP,WOOD
```

Do not add odds dataspecs to the historical backfill path. Backtests use `HR` payouts from `RACE`, and normal sync intentionally keeps `odds_snapshots` empty. For live racecard prediction, use the dedicated realtime `sync-odds` command with `0B30`.

`BLDN` is useful later for deeper pedigree masters (`HN` / `SK` / `BT`), but those records are not wired into SQLite yet.

If data was previously downloaded under a different cache path, that does not automatically make `E:\jravan\cache` initialized from JV-Link's point of view. Treat each cache path as separate JV-Link working state.

## Scheduling

- Use `Windows Task Scheduler`
- Suggested jobs:
  - early morning: `sync --mode incremental`
  - race day morning: `sync --mode race-day`
  - body weight release window: dedicated body weight polling job

Template script:
- [register-scheduled-tasks.ps1](C:/Users/mizum/Documents/Codex/2026-06-18/ai-mvp-jra-python-pandas-scikit/jvlink-batch/scripts/register-scheduled-tasks.ps1)

## Next Steps

1. Confirm actual `JV-Link` runtime registration on the target Windows machine
2. Run `init-db`
3. Run `sync --mode incremental`
4. Inspect `SQLite` output with real JV data
5. Replace the temporary export layer with real `Parquet.Net` writes
