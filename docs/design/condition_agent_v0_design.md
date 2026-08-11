# Condition Agent v0 Design

## 1. Purpose

`Condition Agent v0` は、馬の条件適性を補助的に評価するための Agent である。
対象とする主な観点は以下。

- 距離適性
- コース適性
- 芝 / ダート適性
- 馬場状態適性
- ローテーション適性

現段階では、`index_agent_v0` の主スコアに直接混ぜず、独立 Agent として保存・観察・Validation できる状態を作ることを目的とする。

## 2. Current Position

現在の基盤は以下の順で構成されている。

- Core DB
- `result_time_index_scores`
- `runner_feature_time_index`
- `runner_feature_workout`
- `index_agent_v0`
- `workout_agent_v0.1.1`

`Condition Agent v0` はこの次段として追加する補助 Agent であり、主評価を急いで統合せず、まず比較可能な保存基盤として扱う。

## 3. Scope

### 3.1 In Scope

- `runner_feature_condition` を生成する
- `condition_agent_v0` を `agent_scores` に保存する
- `jra-only` を主軸に summary / Validation を行う
- 地方を含む全体 summary は coverage 監視用として残す

### 3.2 Out Of Scope

- `index_agent_v0` の `strength_score` への統合
- `agent_predictions` への印付け保存
- Article 連携
- ROI 最適化
- Pedigree / Pace / 統括 Prediction の本実装

## 4. Design Principle

- Feature / Agent / Article / Validation の責務を分ける
- `runner_feature_condition` は条件適性観察用の feature cache として扱う
- Core / Raw の事実テーブルは汚さない
- 将来の係数調整や再計算に備え、`feature_version` と `feature_run_id` を持つ
- unknown は低評価ではなく評価不能として扱う

## 5. Data Sources

MVP では以下のみを使う。

- `races`
- `entries`
- `results`
- `payouts`

今回は使わないもの。

- `odds_snapshots`
- `jockey_condition_stats`
- `trainer_condition_stats`
- `course_bias_stats`
- `race_condition_stats`

## 6. Future Leakage Rule

- 対象 race より前の日付の過去走のみを使う
- 同一 `race_id` の結果は使わない
- MVP では `past_race_date < target_race_date` を採用する

## 7. Feature Set

### 7.1 Saved Columns

- `race_id`
- `horse_id`
- `distance_fit_score`
- `course_fit_score`
- `surface_fit_score`
- `going_fit_score`
- `rotation_fit_score`
- `same_condition_runs`
- `similar_condition_runs`
- `same_condition_place_rate`
- `condition_feature_confidence`
- `feature_version`
- `feature_run_id`
- `created_at`
- `updated_at`

### 7.2 Feature Meaning

- `distance_fit_score`: 距離帯の適性
- `course_fit_score`: 同一コースの適性
- `surface_fit_score`: 芝 / ダートの適性
- `going_fit_score`: 馬場状態適性。`exact_core` とは分離して扱う
- `rotation_fit_score`: 休み明け・間隔面の適性
- `same_condition_runs`: exact 条件での過去走数
- `similar_condition_runs`: 類似条件での過去走数
- `same_condition_place_rate`: exact 条件での複勝圏率
- `condition_feature_confidence`: 条件材料の充足度

## 8. Condition Definition

### 8.1 Exact Core

`exact_core` は以下で定義する。

- `course_name`
- `surface`
- `distance_band`

### 8.2 Going Fit

`track_condition` は `exact_core` に含めず、`going_fit_score` として別管理する。

### 8.3 Similar Condition

`similar` は以下で定義する。

- 同一 `surface`
- 同一または隣接 `distance_band`

距離帯は以下。

- `sprint`: 1000-1400
- `mile`: 1500-1800
- `middle`: 1900-2200
- `long`: 2300+

隣接距離帯の例:

- `sprint` と `mile`
- `mile` と `middle`
- `middle` と `long`

## 9. Score Construction

### 9.1 Base Components

各要素を 0-100 で扱う。

- distance: `0.30`
- course: `0.20`
- surface: `0.25`
- going: `0.10`
- rotation: `0.15`

### 9.2 Shrink

sample が少ないときは 50 へ縮める。

```text
adjusted = 50 + (raw - 50) * shrink_factor
shrink_factor = min(sample_count / threshold, 1.0)
```

threshold:

- exact core: `5`
- similar: `8`

### 9.3 Unknown Handling

材料がない場合は unknown とする。

- `raw_score = NULL`
- `normalized_score = NULL`
- `rank = NULL`
- `confidence = 0.0`

unknown は低評価ではなく評価不能である。

## 10. Adopted Confidence Rule

MVP 採用ルールは以下で固定する。

- `0.9`: `exact_core >= 5 and similar >= 8`
- `0.8`: `exact_core >= 3`
- `0.6`: `exact_core >= 1`
- `0.5`: `similar >= 3`
- `0.3`: `similar >= 1 or surface_runs >= 1`
- `0.2`: `prior_run_count >= 1`
- `0.0`: それ以外

### 10.1 Meaning Of Confidence 0.2

`confidence = 0.2` は以下の意味で扱う。

- 条件適性あり、ではない
- 完全 unknown ではない weak-signal
- 統合時や Validation 時には通常の有効シグナルとは分けて扱う

### 10.2 Why This Rule Was Adopted

- unknown を大きく減らせる
- `condition_rank_1 / top3` の成績悪化が見えない
- `raw_score` の歪みが大きくない
- unknown と weak-signal を分けられる

### 10.3 Guardrails

引き続き守ること。

- unknown は低評価ではなく評価不能
- `confidence = 0.2` は強く加点しない
- `strength_score` にはまだ混ぜない
- Article 連携や統括 Prediction はまだ行わない

## 11. DDL

### 11.1 runner_feature_condition

```sql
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
```

```sql
CREATE INDEX IF NOT EXISTS idx_runner_feature_condition_race
  ON runner_feature_condition (race_id);

CREATE INDEX IF NOT EXISTS idx_runner_feature_condition_horse
  ON runner_feature_condition (horse_id);

CREATE INDEX IF NOT EXISTS idx_runner_feature_condition_version
  ON runner_feature_condition (feature_version);
```

### 11.2 prediction_agents Seed

- `agent_id = condition_agent_v0`
- `agent_name = Condition Agent v0`
- `agent_type = condition`

## 12. Code Layout

### 12.1 Feature

- `src/features/condition/schema.py`
- `src/features/condition/repository.py`
- `src/features/condition/generator.py`

### 12.2 Agent

- `src/agents/prediction/condition_agent_v0.py`

### 12.3 Scripts

- `scripts/generate_runner_feature_condition.py`
- `scripts/preview_runner_feature_condition.py`
- `scripts/run_condition_agent_v0.py`
- `scripts/summarize_condition_agent_v0.py`

## 13. CLI

### 13.1 Feature Generation

```text
python scripts/generate_runner_feature_condition.py ^
  --db-path ... ^
  --start-date 2024-01-01 ^
  --end-date 2024-01-31 ^
  --feature-version feature_v0.3.0 ^
  --feature-run-id condition_feature_20240101_20240131_...
```

### 13.2 Feature Preview

```text
python scripts/preview_runner_feature_condition.py ^
  --db-path ... ^
  --race-id 2024010606010101 ^
  --feature-version feature_v0.3.0
```

### 13.3 Agent Save

```text
python scripts/run_condition_agent_v0.py ^
  --db-path ... ^
  --start-date 2024-01-01 ^
  --end-date 2024-01-31 ^
  --feature-version feature_v0.3.0 ^
  --prediction-run-id condition_score_v0_1_0_20240101_20240131_... ^
  --save
```

### 13.4 Summary

```text
python scripts/summarize_condition_agent_v0.py ^
  --db-path ... ^
  --prediction-run-id condition_score_v0_1_0_... ^
  --jra-only ^
  --json
```

## 14. Validation View

主に coverage と signal quality を見る。

### 14.1 Feature Summary

- race_count
- runner_count
- feature_count
- unknown_count / unknown_rate
- confidence distribution
- `same_condition_runs` distribution
- `similar_condition_runs` distribution
- fit score の min / max / avg

### 14.2 Agent Summary

- `condition_rank_1` の勝率 / 複勝率
- `condition_rank_top3` の勝率 / 複勝率
- confidence 帯別成績
- unknown 群の成績
- year 別 coverage / unknown_rate
- `jra-only` と all の切り分け

## 15. MVP Completion Memo

`condition_agent_v0` は以下の状態で MVP 固定とする。

- `exact_core = course_name + surface + distance_band`
- `going_fit_score` は別指標として分離
- `similar = surface + 同一または隣接 distance_band`
- `prior_run_count >= 1` を `confidence = 0.2` の最低救済として採用
- `jra-only` を主軸に評価する

採用判断の根拠:

- `jra-only unknown_rate`: `31.10% -> 10.86%`
- `all unknown_rate`: `26.36% -> 10.30%`
- `condition_rank_1 / top3` の成績は大きく崩れていない
- `raw_score avg` は中立寄りで歪みが小さい
- `confidence = 0.2` 群は weak-signal として自然な成績

この段階では、Condition Agent は「条件適性を強く断定する Agent」ではなく、
「完全 unknown を減らしつつ、条件材料の濃淡を分けて保存できる補助 Agent」として扱う。

## 16. Next Step

Condition Agent v0 は MVP 固定とし、次は Pedigree Agent の基盤追加へ進む。
## Specialist Article Compatibility (2026-07-12)

`condition_agent_v0` now supports standalone specialist article generation.

Implemented behavior:

- Saves both `agent_scores` and `agent_predictions`.
- Uses `agent_predictions.mark` for condition-specific marks.
- Stores generic article-compatible metadata:
  - `strength_score` = condition score
  - `strength_rank` = condition rank
  - `normalized_score`
  - `feature_confidence`
- Stores condition-specific metadata in `metadata_json`:
  - `condition_score`
  - `condition_rank`
  - `distance_fit_score`
  - `course_fit_score`
  - `surface_fit_score`
  - `going_fit_score`
  - `rotation_fit_score`
  - `same_condition_runs`
  - `similar_condition_runs`
  - `condition_feature_confidence`
- Article preview can be generated with `--agent-id condition_agent_v0`.

Interpretation:

- This is a specialist condition-fit opinion, not the integrated final prediction.
- `going_fit_score` remains a separate condition signal.
- `strength_score` is an article-compatible generic field and means condition score in this context.
- The supervisor / integrated prediction remains future work.
