# MVP Current State

## 1. Project Goal

このプロジェクトは単なる競馬予想ツールではなく、**競馬メディア基盤**を構築することを目的としています。  
JRA-VAN / JV-Link から取得した競馬データを、Raw/Core DB、Feature、Prediction、Article の各層へ流し、最終的に AI 予想キャラクターによる予想記事とレース後検証へつなげる構成です。

狙っている全体像は以下です。

- JRA-VAN データを安定取得する
- SQLite Core DB に正規化して蓄積する
- Python 側で Feature を生成する
- Prediction Agent が予想スコアと印を出す
- Article 層が保存済み予想を記事用入力へ整形する

## 2. Current MVP Status

2026-07-08 時点の MVP 到達点は以下です。

- `RACE` 取得済み
- `DIFN` 取得済み
- Raw/Core DB 作成済み
- `Time Index v0.1` 生成済み
- `runner_feature_time_index` 生成済み
- `runner_feature_workout` 生成済み
- `runner_feature_condition` 生成済み
- `runner_feature_pedigree` 生成済み
- `runner_feature_pace` 生成済み
- `Prediction Agent v0` 保存済み
- `Prediction Agent v0` Validation 済み
- `workout_agent_v0.1.1` MVP 固定済み
- `condition_agent_v0` MVP 固定済み
- `pedigree_agent_v0.1.1` MVP 固定済み
- `pace_agent_v0.1.2` MVP 固定済み
- Article 用 `prediction reader` 実装済み
- Article 用 `article input schema / builder` 実装済み
- 記事本文生成は未着手

## 3. Data Flow

現在のデータフローは以下です。

```text
JV-Link
  -> C# batch
  -> SQLite Core DB
  -> Python repositories
  -> result_time_index_scores
  -> runner_feature_time_index
  -> Prediction Agent v0
  -> agent_scores / agent_predictions
  -> Article input
```

役割分担は明確です。

- C# 側: JV-Link COM 呼び出し、JVOpen/JVGets、SQLite への保存
- Python 側: 保存済み SQLite の読取、Feature 生成、Prediction、Article 入力整形

## 4. DB Layers

### Core

- `races`
- `entries`
- `results`
- `payouts`
- `horses`
- `pedigree_ancestors`

補助テーブルとして以下も運用中です。

- `race_laps`
- `race_pace_metrics`
- `body_weights`
- `workouts`
- `checkpoints`

### Feature

- `time_index_baselines`
- `result_time_index_scores`
- `runner_feature_time_index`

### Prediction

- `prediction_runs`
- `prediction_agents`
- `agent_scores`
- `agent_predictions`

### Article

Article テーブル保存はまだ未実装です。現時点では以下の読み出し・整形層があります。

- `prediction reader`
- `article input schema`
- `article input builder`

## 5. Data Coverage

現在の主要スナップショット DB:

- `E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db`

対象期間:

- 取得対象方針: `2016-01-01` 〜 `2026-07-08`
- 実データ上の `races.date` 範囲: `2016-01-01` 〜 `2026-07-05`

件数概要:

- `races`: `57,708`
- `entries`: `721,124`
- `results`: `721,124`
- `payouts`: `290,707`
- `horses`: `227,592`
- `pedigree_ancestors`: `2,987,712`
- `time_index_baselines`: `8,557`
- `result_time_index_scores`: `721,124`
- `runner_feature_time_index`: `721,124`
- `prediction_runs`: `5`
- `prediction_agents`: `1`
- `agent_scores`: `365,593`
- `agent_predictions`: `365,593`

注記:

- `agent_scores / agent_predictions` は全レース全期間を保存した総量ではなく、実行済み prediction run の合計件数です
- 最新の全期間 Prediction 保存 run は 2021-01-01 〜 2026-07-08 対象です

## 6. Time Index Summary

`Time Index` は 2 層に分かれています。

### `result_time_index_scores`

レース後に確定する**走破評価**です。  
`results` と `races` を元に、条件別 baseline と比較して各走の指数を付与しています。

MVP の基本方針:

- `baseline_seconds` は条件内の勝ち馬タイム中央値
- fallback あり
  - `exact_class`
  - `no_class`
  - `course_surface_distance`
- `time_index_score` は clamp 済み
- 全期間生成済み

現状の概要:

- 件数: `721,124`
- `time_index_score` min/max/avg: `22.0 / 108.0 / 60.48`

### `runner_feature_time_index`

レース前に使う**事前特徴量**です。  
各出走馬について、対象レース日より前の `result_time_index_scores` だけを参照して集計しています。

主な特徴量:

- `recent_n_runs`
- `recent_3_mean`
- `recent_5_mean`
- `recent_5_max`
- `recent_5_min`
- `last_time_index_score`
- `time_index_trend`
- `days_since_last_race`
- `same_course_mean`
- `same_distance_mean`
- `same_surface_mean`
- `feature_confidence`

future leakage 対策:

- `target race date` より前のレースのみ利用
- 同一 `race_id` の `result_time_index_scores` は不使用
- MVP では `date < target_date` を採用

現状の概要:

- 件数: `721,124`
- 過去走なし: `75,281`
- `feature_confidence` 平均: `0.675`

## 7. Prediction Agent v0 Summary

`Prediction Agent v0` は機械学習ではなく、**ルールベース**です。

入力の中心:

- `recent_5_mean`
- `recent_3_mean`
- `last_time_index_score`
- `time_index_trend`
- `recent_n_runs`
- `days_since_last_race`
- `feature_confidence`
- `popularity`
- `win_odds`

スコア設計:

- `strength_score`: 能力軸
- `value_score`: 人気・オッズとのズレによる妙味軸

印の扱い:

- `◎ / ○ / △`: strength 系
- `▲ / ☆`: value 系
- `danger_flag`: v0 では参考扱い

保存仕様:

- `agent_scores` に strength 系のスコアと順位を保存
- `agent_predictions` に印・理由・要約を保存
- `metadata_json` に以下の構造化データを保存
  - `strength_score`
  - `strength_rank`
  - `normalized_score`
  - `value_score`
  - `value_rank`
  - `popularity_rank`
  - `win_odds`
  - `feature_confidence`
  - `recent_n_runs`
  - `days_since_last_race`
  - `danger_flag`

## 8. Validation Summary

### runner_feature_time_index の事前 Validation

`result_time_index_scores` の後知恵評価ではなく、レース前に利用可能な `runner_feature_time_index` を用いた Validation を実施済みです。

確認済み事項:

- `recent_5_mean` の順位に単調性あり
- 上位馬ほど勝率・複勝率・平均着順が改善
- ただし ROI は 1.0 未満
- 市場人気と一定の相関があり、完全な歪み取りには未到達

### Prediction Agent v0 の全期間 Validation

対象:

- `2021-01-01` 〜 `2026-07-08`
- 保存済み run ベースで Validation 実施済み

主要結果:

- `strength_rank=1`
  - 勝率 `0.1685`
  - 複勝率 `0.4313`
  - 単勝ROI `0.7133`
  - 複勝ROI `0.7865`
- `value_rank=1`
  - 勝率 `0.0418`
  - 複勝率 `0.2009`
  - 単勝ROI `0.7081`
  - 複勝ROI `0.7492`
- `◎`
  - 勝率 `0.1748`
  - 複勝率 `0.4463`
  - 単勝ROI `0.7310`
  - 複勝ROI `0.7948`

解釈:

- ROI はまだ 1.0 未満
- ただし `strength_rank` の単調性は確認済み
- `value_score` は妙味候補抽出として使えるが改善余地あり

## 9. Article Readiness

Article 生成の前段はすでに整っています。

できること:

- `prediction_run_id + race_id` で記事用予想データを取得できる
- mark 順に並んだ出走馬一覧を返せる
- `strength_score / value_score / rank / confidence / popularity / win_odds` を取得できる
- `evaluation_summary / positive_reasons / negative_reasons` を取得できる
- `metadata_json` から `value_score / value_rank` を復元できる
- 新馬戦や `◎不在` ケースも JSON が壊れない

実装済みモジュール:

- `src/articles/prediction_reader.py`
- `src/articles/article_input_schema.py`
- `src/articles/article_input_builder.py`
- `scripts/build_article_input_preview.py`

現状の到達点:

- Article 本文生成そのものは未実装
- ただし本文生成に渡す JSON 形式は確定しつつある

## 10. Known Limitations

- `WH / SLOP / WOOD` は未取得
- 調教・馬場・血統 Agent は未統合
- `danger_flag` は未成熟
- ROI 最適化は未実施
- 市場情報は現状 `results` 由来であり、本番予想では予想時点オッズへの置換が必要
- 自動更新は未実装
- Article 本文生成は未実装
- Validation は MVP 段階であり、運用用の完全版レポートには未到達

## 11. Next Steps

優先度の高い次作業は以下です。

1. Article 本文生成
2. Article template generation
3. `2026` 以降の週次更新運用
4. `WH / SLOP / WOOD` の段階追加
5. `Prediction Agent v0.2` 改善
6. Validation 本実装

補足:

- Article 入力スキーマはすでに実装済み
- 次に本当に必要なのは、その入力を使って安定した本文テンプレートを組み立てる層です
## 12. Status Corrections 2026-07-09

This section corrects older statements that may remain elsewhere in this document.

- Article table save is already implemented.
- Saved article preview is already implemented.
- Article input builder can now read `runner_feature_workout` by `race_id + horse_id`.
- Workout-derived article supplements are implemented in the Article layer for major marks.

Still true:

- The main snapshot DB does not yet contain full `SLOP / WOOD` backfill.
- Workout data is not yet mixed into the Prediction main strength score.

## 13. Workout MVP Status 2026-07-09

Phase 2 Workout is now connected through the current MVP path:

- recent workout rows are stored in `workouts`
- `runner_feature_workout` is generated and saved
- Article input can read workout features by `race_id + horse_id`
- article preview/save can show workout supplements for major marks
- workout data remains a support layer and is not yet mixed into the Prediction main strength score

Coverage note:

- current workout-derived features cover only the races that have already been generated from the recent workout ingestion window
- wide historical `SLOP / WOOD` backfill is still a separate follow-up task
