# 現在の実装整理

最終更新: 2026-07-12

## 1. 目的

このドキュメントは、現時点の競馬メディア基盤MVPがどこまで実装されているかを整理するためのものです。

このプロジェクトは、単なる予想記事生成ツールではありません。以下を一貫して扱うための、競馬予想・機械学習・メディア展開の基盤です。

- JRA-VAN / JV-Link からのデータ取得
- SQLite を中心にした Core DB
- 予想に使う Feature 生成
- 複数の専門家Agentによる予想
- 予想結果のValidation
- Article input / テンプレート記事生成
- 将来のAIキャラクター・メディア展開

基本方針は責務分離です。

- C# batch は JV-Link COM 呼び出し、SDK構造体パース、SQLite保存を担当する。
- Python は保存済みSQLiteを読み、Feature / Agent / Validation / Article を担当する。
- 新しいFeatureは、いきなり主スコアに混ぜず、まず保存・確認・比較できる形にする。

## 2. メインDB

現在のメインスナップショットDB:

```text
E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db
```

`odds_snapshots` 追加前のバックアップ:

```text
E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex_before_odds_schema_20260712.db
```

現在DB内の `races.date` 範囲:

```text
min: 2016-01-01
max: 2026-07-05
```

多くのFeature / Agent実行で対象にしている運用上の期間:

```text
2016-01-01 〜 2026-07-08
```

注意:

- `2026-07-08` はFeature / Prediction生成時の対象終了日です。
- 現在DB内で確定レースとして入っている最新 `races.date` は `2026-07-05` です。

## 3. データフロー

基本フロー:

```text
JV-Link
  -> C# batch
  -> SQLite Core DB
  -> Python repositories
  -> Feature tables
  -> Specialist agents
  -> agent_scores / agent_predictions
  -> Validation
  -> Article input / article tables
```

出馬表予想では、レース前snapshotの枝が追加されています。

```text
JV-Link RACE option=2
  -> sync-entries
  -> racecard_snapshots / racecard_entries
  -> racecard preview

JV-Link 0B30 via JVRTOpen
  -> sync-odds
  -> odds_snapshots
  -> popularity / win_odds / value_score
```

## 4. DBレイヤーの現状

### Core / Raw

| table | rows | 状態 |
|---|---:|---|
| `races` | 57,708 | 稼働中 |
| `entries` | 721,124 | 稼働中 |
| `results` | 721,124 | 稼働中 |
| `payouts` | 290,707 | 稼働中 |
| `horses` | 227,592 | 稼働中 |
| `pedigree_ancestors` | 2,987,712 | 稼働中 |
| `race_laps` | 287,129 | 稼働中 |
| `race_pace_metrics` | 57,708 | 稼働中 |
| `body_weights` | 718,385 | 稼働中 |
| `workouts` | 5,732,323 | 稼働中 |
| `checkpoints` | 1 | 稼働中 |

### Racecard / Snapshot

| table | rows | 状態 |
|---|---:|---|
| `racecard_snapshots` | 0 | メインDBにschema追加済み |
| `racecard_entries` | 0 | メインDBにschema追加済み |
| `odds_snapshots` | 0 | メインDBにschema追加済み |

出馬表とオッズ取得は検証DBで確認済みです。

```text
E:\jravan\jravan_racecard_test.db
```

メインDBにはテーブルはありますが、現時点ではライブ出馬表・オッズsnapshotはまだ入っていません。

### Feature

| table | rows | 状態 |
|---|---:|---|
| `time_index_baselines` | 8,557 | 稼働中 |
| `result_time_index_scores` | 721,124 | 稼働中 |
| `runner_feature_time_index` | 721,124 | 稼働中 |
| `runner_feature_workout` | 348,458 | 2021〜2026生成済み |
| `runner_feature_condition` | 721,124 | 稼働中 |
| `runner_feature_pedigree` | 1,442,248 | 複数version / runあり |
| `runner_feature_pace` | 779,964 | 複数version / runあり |

### Prediction

| table | rows | 状態 |
|---|---:|---|
| `prediction_runs` | 32 | 稼働中 |
| `prediction_agents` | 5 | 稼働中 |
| `agent_scores` | 7,808,953 | 稼働中 |
| `agent_predictions` | 365,665 | 稼働中 |

`agent_scores` は、馬単位のスコア保存テーブルです。

現在の主キー:

```text
prediction_run_id + race_id + horse_id + agent_id
```

このため、同じ予想基盤内で複数の専門家Agentを共存できます。

`agent_predictions` は、馬単位の見解・印の保存テーブルです。

主に以下を保存します。

- 印
- 予想順位
- confidence
- 評価要約
- positive / negative reasons
- metadata JSON

### Validation

| table | rows | 状態 |
|---|---:|---|
| `validation_runs` | 2 | 稼働中 |
| `validation_race_results` | 19,359 | 稼働中 |
| `validation_horse_results` | 267,143 | 稼働中 |

`validation_summary_stats` のような集計保存テーブルは、まだ作っていません。現時点では、保存済みValidation行からCLIで都度集計します。

### Article

| table | rows | 状態 |
|---|---:|---|
| `article_generation_runs` | 7 | 稼働中 |
| `articles` | 7 | 稼働中 |
| `article_sections` | 43 | 稼働中 |

Article生成はテンプレートベースです。LLM連携はまだ実装していません。

## 5. 実装済みの取得コマンド

### Historical / Core

C# batch側に以下を実装済みです。

- `init-db`
- `db-summary`
- `sync`
- `sync-range`
- `sync-entries`
- `sync-odds`
- `JVOpen / JVRTOpen` のprobe / scan補助コマンド

過去データbackfillの主なdataspec:

- `RACE`
- `DIFN`
- `SLOP`
- `WOOD`

### 出馬表

`sync-entries` でレース前の出馬表snapshotを保存します。

保存先:

- `racecard_snapshots`
- `racecard_entries`

確認済みの取得元:

- `RACE option=2`
- `RA / SE / JG` レコードストリーム

現在の制限:

- `JG` の取消・除外情報を `racecard_entries.entry_status` に反映する処理は未実装です。
- 出馬表取得時の `RA` について、`race_name` や一部のsurface / condition mappingはparser cleanupが必要です。

### オッズ

`sync-odds` でリアルタイム系オッズsnapshotを保存します。

- source: `JVRTOpen`
- dataspec: `0B30`
- key: `race_id`
- record type: `O1`
- target table: `odds_snapshots`

確認済みの検証race:

```text
2026071202011001
```

保存確認済み:

```text
WIN: 12
PLACE: 12
QUINELLA: 66
TRIO: 220
TRIFECTA: 1320
```

出馬表previewで現在使っているのは `WIN` のみです。

## 6. 実装済みFeature

### Time Index

2層で実装済みです。

- `result_time_index_scores`: レース後の走破評価
- `runner_feature_time_index`: レース前に使える過去走特徴量

future leakage対策:

- 対象レース日より前のレースのみ使う
- 同一race_idは絶対に使わない
- MVPでは `date < target_date` を採用

主なversion:

```text
feature_v0.1.0
```

### Workout

実装済み:

- `SLOP / WOOD` 由来の `workouts` 取り込み
- `runner_feature_workout`
- `workout_agent_v0`
- Article向け調教補足素材

固定扱いのscore version:

```text
workout_score_v0.1.1
```

解釈:

- 状態面・調教材料の補助評価
- indexの `strength_score` には混ぜていない
- unknownは低評価ではなく評価不能として扱う

### Condition

実装済み:

- `runner_feature_condition`
- `condition_agent_v0`

MVP confidence rule:

```text
0.9: exact_core >= 5 and similar >= 8
0.8: exact_core >= 3
0.6: exact_core >= 1
0.5: similar >= 3
0.3: similar >= 1 or surface_runs >= 1
0.2: prior_run_count >= 1
0.0: otherwise
```

解釈:

- `0.2` は「条件適性あり」ではなく weak signal
- 馬場状態は `going_fit_score` として分離
- indexの `strength_score` には混ぜていない

### Pedigree

実装済み:

- `runner_feature_pedigree`
- `pedigree_agent_v0`

固定扱いのversion:

```text
feature_version: feature_v0.4.1
prediction_version: pedigree_score_v0.1.1
feature_run_id: pedigree_feature_20160101_20260708_20260710_v041
prediction_run_id: pedigree_score_v0_1_1_20160101_20260708_20260710
```

解釈:

- 父・母父ベースのv0
- JRA限定ではcoverageが高い
- confidenceは血統材料の厚さであり、予想力そのものではない
- ニックス、インブリード、系統分類はFuture Work

### Pace

実装済み:

- `runner_feature_pace`
- `pace_agent_v0`

固定扱いのversion:

```text
pace_score_v0.1.2
feature_v0.5.2
```

解釈:

- 想定ペースと脚質適性を見る
- クラス別のペース閾値調整を採用済み
- indexの `strength_score` には混ぜていない

## 7. 専門家Agentの現状

| agent | 状態 | 主な役割 |
|---|---|---|
| `index_agent_v0` | 稼働中 | Time Index中心の指数予想 |
| `pace_agent_v0` | 稼働中 | 展開・ペース専門 |
| `condition_agent_v0` | 稼働中 | コース・距離・馬場・ローテ適性 |
| `pedigree_agent_v0` | 稼働中 | 父・母父ベースの血統適性 |
| `workout_agent_v0` | 稼働中 | 調教・状態面の補助評価 |
| `supervisor_agent_v0` | 未実装 | 将来の統括判断 |

現在の方針:

- 専門家Agentは独立して保存・観察する。
- 統括スコアはまだ作らない。
- 専門家スコアは `index_agent_v0` の `strength_score` に混ぜない。

## 8. Articleの現状

実装済み:

- prediction reader
- article input builder
- article schema
- template writer
- article save / preview
- 既存専門家Agentの単独記事互換
- workout supplement material

未実装:

- LLMによる本文生成
- キャラクター別の語り口レイヤー
- 統括Agent記事
- 買い目生成

現在の方針:

- 記事本文は保存済みPrediction出力から生成する。
- Agent固有の文言は、スコア計算ロジックに密結合させない。
- コメント素材は、記事だけでなく将来の台本・キャラクター発話にも流用できる形を意識する。

## 9. Validationの現状

実装済み:

- 保存済みPredictionのValidation
- validation run tracking
- race単位のValidation結果
- horse単位のValidation結果
- validation summary CLI
- `mark_name` / `mark_unicode_escape` による印確認

未実装:

- validation summary table
- review note table
- run比較ダッシュボード
- ROI最適化

重要な解釈:

- `result_time_index_scores` のValidationは後知恵の走破評価であり、予想精度ではない。
- `runner_feature_*` と保存済みPredictionのValidationが、よりレース前予想に近い評価です。

## 10. 出馬表previewの現状

実装済み:

- racecard repository
- racecard preview
- racecard index agent preview
- racecard specialist agents preview
- `odds_snapshots` の `WIN` を使った `popularity / win_odds / value_score`

確認済みフロー:

```text
sync-entries -> racecard_entries
sync-odds -> odds_snapshots
preview_racecard_index_agent_v0.py
preview_racecard_specialist_agents.py
```

現在の制限:

- メインDBには `racecard_* / odds_snapshots` テーブルはあるが、行はまだ0件
- 検証DBでは出馬表・オッズ取得済み
- racecard parser cleanupが必要
- 取消・除外の反映が未実装

## 11. 重要なローカルファイル

メインDBのschema maintenanceに使ったローカル設定:

```text
E:\keiba-media-platform\config\local.main_snapshot.json
```

このファイルは `config/local.*.json` としてGit管理対象外です。

C# build時に使うSDK構造体パス:

```powershell
$env:JVLINK_SDK_STRUCT_PATH='E:\shin-keiba\JRA-VAN Data Lab. SDK Ver4.9.0.2\JV-Data構造体\C#版\JVData_Struct.cs'
```

## 12. 現在の既知の不足

- `supervisor_agent_v0` は未実装
- メインDBにはライブ出馬表・オッズsnapshotがまだ入っていない
- `JG` の取消・除外反映が未実装
- 出馬表 `RA` parserに未整理項目がある
- オッズpreviewで使っているのは `WIN` のみ
- `PLACE` は保存できるが value logic には未接続
- 専門家Agentは独立しており、統合スコアはまだない
- Articleはテンプレートベースで、LLM連携は未実装
- キャラクター口調・personaレイヤーは未実装
- 自動週次更新は未実装
- 本格的な運用監視は未実装

## 13. 次に判断すべき候補

次の作業候補は以下です。

1. レース後更新・振り返りフローの整備
   - 速報Validation
   - JRA-VAN正式更新後の正式Validation
   - 速報振り返り素材
   - 正式振り返り素材
   - 設計: `docs/design/post_race_review_flow.md`

2. 出馬表ライブ運用の安定化
   - メインDBへの `sync-entries`
   - メインDBへの `sync-odds`
   - parser cleanup
   - 取消・除外反映

3. 統括Agent設計
   - 専門家Agent出力の入力仕様を定義
   - disagreement / confidence の扱いを定義
   - `supervisor_agent_v0` を既存Predictionテーブルへ保存

4. Articleレイヤー改善
   - 専門家Agent別テンプレート
   - 統括Agent記事テンプレート
   - キャラクター口調レイヤー

5. Validation比較の強化
   - run比較CLI
   - 専門家Agent vs 統括Agent比較
   - 出馬表originの予想を、結果確定後に検証

6. 運用自動化
   - まず手動runbookを固める
   - その後にタスクスケジューラ化
