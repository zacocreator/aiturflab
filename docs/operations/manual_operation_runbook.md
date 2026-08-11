# 手動運用Runbook

最終更新: 2026-07-12

## 1. 目的

このドキュメントは、現時点の競馬メディア基盤を手動で運用するための手順書です。

対象範囲:

- メインSQLite DBの確認・更新
- 出馬表snapshotの取得
- オッズsnapshotの取得
- 出馬表ベースのAgent preview
- 保存済みPrediction / Validation / Articleの実行

現時点では完全自動化は対象外です。まず手動で安全に回せる状態を優先します。

## 2. 標準パス

ワークスペース:

```text
E:\keiba-media-platform
```

メインDB:

```text
E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db
```

メインDB用ローカル設定:

```text
E:\keiba-media-platform\config\local.main_snapshot.json
```

JV-Link cache:

```text
E:\jravan\cache
```

出馬表検証DB:

```text
E:\jravan\jravan_racecard_test.db
```

出馬表検証cache:

```text
E:\jravan\cache_racecard_test
```

C# batch実行ファイル:

```text
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe
```

## 3. 事前環境

C# batchのbuildや実行前に、SDK構造体パスを設定します。

```powershell
$env:JVLINK_SDK_STRUCT_PATH='E:\shin-keiba\JRA-VAN Data Lab. SDK Ver4.9.0.2\JV-Data構造体\C#版\JVData_Struct.cs'
```

build確認:

```powershell
dotnet build E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\JvDataBatch.csproj --no-restore
```

期待結果:

- build成功
- SDK構造体や既存parser由来のnullability warningは出る可能性あり
- errorは0

## 4. メインDBを触る前のルール

schema変更や大きなデータ更新の前には、必ずメインDBをバックアップします。

例:

```powershell
Copy-Item `
  -LiteralPath E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  -Destination E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex_before_manual_update_YYYYMMDD.db
```

DB summary確認:

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe db-summary `
  --config E:\keiba-media-platform\config\local.main_snapshot.json
```

現在の主な期待件数:

```text
races: 57708
entries: 721124
results: 721124
workouts: 5732323
odds_snapshots: 0
```

## 5. schema初期化

既存DBに新しいテーブルを追加するときは `init-db` を使います。

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe init-db `
  --config E:\keiba-media-platform\config\local.main_snapshot.json
```

`CREATE TABLE IF NOT EXISTS` ベースなので、既存データは削除されません。

現在のメインDBには、以下のテーブルは追加済みです。

- `racecard_snapshots`
- `racecard_entries`
- `odds_snapshots`

## 6. 出馬表取得

レース前の出馬表snapshotは `sync-entries` で取得します。

メインDBへの実行例:

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe sync-entries `
  --from 2026-07-12 `
  --to 2026-07-12 `
  --dataspec RACE `
  --option 2 `
  --config E:\keiba-media-platform\config\local.main_snapshot.json
```

この処理の内容:

- `RACE option=2` を読む
- `RA` を `races` に保存する
- `SE` を `racecard_entries` に保存する
- raceごとに `racecard_snapshots` を作る
- `results` は保存しない
- Coreの `entries` は更新しない

推奨:

- parserやコマンド変更直後は、先に検証DBで実行する
- 問題なければメインDBで実行する

既知の制限:

- `JG` の取消・除外は、まだ `racecard_entries.entry_status` へ反映していない
- 出馬表由来の一部race項目はparser cleanupが必要

## 7. オッズ取得

リアルタイム系オッズsnapshotは `sync-odds` で取得します。

単一race:

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe sync-odds `
  --race-id 2026071202011001 `
  --dataspec 0B30 `
  --config E:\keiba-media-platform\config\local.main_snapshot.json
```

複数race:

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe sync-odds `
  --race-id 2026071202011001,2026071202011002 `
  --dataspec 0B30 `
  --config E:\keiba-media-platform\config\local.main_snapshot.json
```

この処理の内容:

- `JVRTOpen` を使う
- dataspec は `0B30`
- key は `race_id`
- `O1` を読む
- `odds_snapshots` に保存する

保存されるbet type:

- `WIN`
- `PLACE`
- `QUINELLA`
- `TRIO`
- `TRIFECTA`

現在previewで使うもの:

- `WIN` のみ
- `WIN` から `win_odds` を作る
- `win_odds` 昇順で `popularity` を作る
- `WIN` がある場合だけ value logic を有効化する

## 8. 出馬表preview

### index_agent_v0のみ

```powershell
python E:\keiba-media-platform\scripts\preview_racecard_index_agent_v0.py `
  --racecard-db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --feature-db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --race-id 2026071202011001 `
  --feature-version feature_v0.1.0
```

確認項目:

- `market_data_available`
- `value_score_policy`
- `popularity`
- `win_odds`
- 印付き馬

オッズ取得済みなら以下になります。

```text
market_data_available: true
value_score_policy: enabled_from_odds_snapshots
```

オッズ未取得なら以下の扱いです。

```text
market_data_available: false
value logic disabled
```

### 全専門家Agent

```powershell
python E:\keiba-media-platform\scripts\preview_racecard_specialist_agents.py `
  --racecard-db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --feature-db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --race-id 2026071202011001
```

実行されるAgent:

- `index_agent_v0`
- `pace_agent_v0`
- `condition_agent_v0`
- `pedigree_agent_v0`
- `workout_agent_v0`

これはpreview専用です。Prediction保存は行いません。

## 9. 過去Featureの再生成

意図的にFeatureを作り直すときだけ実行します。

### Time Index

```powershell
python E:\keiba-media-platform\scripts\generate_time_index_mvp.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2016-01-01 `
  --end-date 2026-07-08 `
  --feature-version feature_v0.1.0
```

### Runner Time Index Feature

```powershell
python E:\keiba-media-platform\scripts\generate_runner_feature_time_index.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2016-01-01 `
  --end-date 2026-07-08 `
  --feature-version feature_v0.1.0
```

### Workout Feature

```powershell
python E:\keiba-media-platform\scripts\generate_runner_feature_workout.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2021-01-01 `
  --end-date 2026-07-08 `
  --feature-version feature_v0.2.0
```

### Condition Feature

```powershell
python E:\keiba-media-platform\scripts\generate_runner_feature_condition.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2016-01-01 `
  --end-date 2026-07-08 `
  --feature-version feature_v0.3.0
```

### Pedigree Feature

```powershell
python E:\keiba-media-platform\scripts\generate_runner_feature_pedigree.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2016-01-01 `
  --end-date 2026-07-08 `
  --feature-version feature_v0.4.1 `
  --feature-run-id pedigree_feature_20160101_20260708_20260710_v041
```

注意:

- pedigreeの全期間生成は比較的重いです。

### Pace Feature

```powershell
python E:\keiba-media-platform\scripts\generate_runner_feature_pace.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2016-01-01 `
  --end-date 2026-07-08 `
  --feature-version feature_v0.5.2
```

## 10. 保存済みAgent実行

### Index Agent

現在の主run:

```text
prediction_v0_1_0_20210101_20260708_20260708105248
```

実行例:

```powershell
python E:\keiba-media-platform\scripts\run_prediction_agent_v0_save.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2021-01-01 `
  --end-date 2026-07-08 `
  --feature-version feature_v0.1.0
```

### Workout Agent

固定扱いのscore version:

```text
workout_score_v0.1.1
```

実行例:

```powershell
python E:\keiba-media-platform\scripts\run_workout_score_v0.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2021-01-01 `
  --end-date 2026-07-08 `
  --feature-version feature_v0.2.0 `
  --prediction-version workout_score_v0.1.1 `
  --save
```

### Condition Agent

```powershell
python E:\keiba-media-platform\scripts\run_condition_agent_v0.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2016-01-01 `
  --end-date 2026-07-08 `
  --feature-version feature_v0.3.0 `
  --save
```

### Pedigree Agent

現在の主run:

```text
pedigree_score_v0_1_1_20160101_20260708_20260710
```

実行例:

```powershell
python E:\keiba-media-platform\scripts\run_pedigree_agent_v0.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2016-01-01 `
  --end-date 2026-07-08 `
  --feature-version feature_v0.4.1 `
  --prediction-version pedigree_score_v0.1.1 `
  --save
```

### Pace Agent

現在の主run:

```text
pace_score_v0_1_2_20160101_20260708_20260710
```

実行例:

```powershell
python E:\keiba-media-platform\scripts\run_pace_agent_v0.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2016-01-01 `
  --end-date 2026-07-08 `
  --feature-version feature_v0.5.2 `
  --prediction-version pace_score_v0.1.2 `
  --save
```

## 11. run確認

ValidationやArticle作業の前に `list_runs.py` でrunを確認します。

```powershell
python E:\keiba-media-platform\scripts\list_runs.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --type all `
  --latest `
  --json
```

注意:

- `--latest` は smoke-test や専門家Agentの小範囲runを返すことがあります。
- index baselineのValidation / Articleでは、意図がなければ既知の主runを使います。

主なindex run:

```text
prediction_v0_1_0_20210101_20260708_20260708105248
```

## 12. Validation

Validation保存:

```powershell
python E:\keiba-media-platform\scripts\run_validation_save.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --prediction-run-id prediction_v0_1_0_20210101_20260708_20260708105248
```

現在の主Validation run:

```text
validation_v0_1_0_prediction_v0_1_0_20210101_20260708_20260708105248_20260709014455
```

Validation summary:

```powershell
python E:\keiba-media-platform\scripts\summarize_validation_run.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --validation-run-id validation_v0_1_0_prediction_v0_1_0_20210101_20260708_20260708105248_20260709014455
```

保存済みValidation preview:

```powershell
python E:\keiba-media-platform\scripts\preview_saved_validation.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --validation-run-id validation_v0_1_0_prediction_v0_1_0_20210101_20260708_20260708105248_20260709014455 `
  --race-limit 3 `
  --horse-limit 10
```

端末で印が文字化けして見える場合は、以下で確認します。

- `mark_name`
- `mark_unicode_escape`

DB上の印はUTF-8として保存されています。

## 13. Article生成

1レース分の記事保存:

```powershell
python E:\keiba-media-platform\scripts\run_article_generation_save.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --prediction-run-id prediction_v0_1_0_20210101_20260708_20260708105248 `
  --race-id 2024010606010101
```

保存済み記事preview:

```powershell
python E:\keiba-media-platform\scripts\preview_saved_article.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --article-generation-run-id <article_generation_run_id>
```

現在のArticle層:

- テンプレートベース
- LLMなし
- 買い目生成なし
- 保存済みAgent predictionから専門家別記事を作れる構造

## 14. Summary / Inspection系コマンド

Workout feature summary:

```powershell
python E:\keiba-media-platform\scripts\summarize_runner_feature_workout.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2021-01-01 `
  --end-date 2026-07-08 `
  --feature-version feature_v0.2.0 `
  --summary-only `
  --skip-race-coverage
```

Workout score summary:

```powershell
python E:\keiba-media-platform\scripts\summarize_workout_score_v0.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --prediction-run-id <workout_prediction_run_id> `
  --jra-only
```

Condition summary:

```powershell
python E:\keiba-media-platform\scripts\summarize_condition_agent_v0.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --prediction-run-id <condition_prediction_run_id> `
  --jra-only
```

Pedigree summary:

```powershell
python E:\keiba-media-platform\scripts\summarize_pedigree_agent_v0.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --prediction-run-id <pedigree_prediction_run_id> `
  --jra-only
```

Pace summary:

```powershell
python E:\keiba-media-platform\scripts\summarize_pace_agent_v0.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --prediction-run-id <pace_prediction_run_id> `
  --jra-only
```

## 15. 推奨する手動レース週フロー

ライブ予想previewを作る場合の基本順序です。

1. schema変更や大量更新がある場合はDBをバックアップする。
2. `db-summary` でDB状態を確認する。
3. `sync-entries` で出馬表を取得する。
4. `sync-odds` でオッズを取得する。
5. 出馬表ベースで `index_agent_v0` をpreviewする。
6. 出馬表ベースで全専門家Agentをpreviewする。
7. 出力が妥当なら、そのraceのPrediction保存に進むか判断する。
8. Article previewまたはArticle保存を行う。
9. 結果確定後にValidationする。

現時点では、racecard parserと取消・除外反映が安定するまで自動化しません。

## 16. 安全ルール

- バックアップなしでメインDBを上書きしない。
- historical backfill と live racecard capture を同じコマンドで混ぜない。
- `odds_snapshots` は取得時点のオッズであり、最終オッズとは限らない。
- ライブ予想で post-race の `results.popularity / win_odds` を使わない。
- レース前市場情報は `odds_snapshots` を使う。
- 専門家Agentのunknownは低評価ではなく評価不能として扱う。
- 統括Agent設計なしに、専門家スコアをindexの `strength_score` へ混ぜない。

## 17. 次の運用ギャップ

安定した週次運用にする前に、以下を埋める必要があります。

1. レース後更新・振り返りフローを固める。
   - 設計: `docs/design/post_race_review_flow.md`
   - 速報Validationと正式Validationを分ける。
2. `JG` の取消・除外を `racecard_entries` に反映する。
3. 出馬表 `RA` parser を整理する。
4. メインDBで live `sync-entries` を確認する。
5. メインDBで live `sync-odds` を確認する。
6. 出馬表originのPrediction保存フローを作る。
7. 結果確定後、出馬表originのPredictionをValidationする。
8. 手動チェックリストをさらに短く整理する。
9. 上記が安定してからタスクスケジューラ化する。
