# Pedigree Agent v0 Design

## 1. Purpose

`Pedigree Agent v0` は、血統視点の条件適性を補助的に評価するための Agent である。

現段階の目的は次のとおり。

- `index_agent_v0` / `workout_agent_v0.1.1` / `condition_agent_v0` と並ぶ独立 Agent として保存できるようにする
- `runner_feature_pedigree` を生成し、`pedigree_agent_v0` を `agent_scores` に保存する
- summary / validation で coverage・confidence・score 分布を観察できる状態にする
- `strength_score` や統括 Prediction にはまだ混ぜない

## 2. Current Position

現在の基盤は次の順で構成されている。

- Core DB
- `result_time_index_scores`
- `runner_feature_time_index`
- `runner_feature_workout`
- `runner_feature_condition`
- `index_agent_v0`
- `workout_agent_v0.1.1`
- `condition_agent_v0`

`Pedigree Agent v0` はこの次段として追加する補助 Agent であり、まずは保存・観察・比較可能な独立基盤として扱う。

## 3. Scope

### 3.1 In Scope

- `runner_feature_pedigree` の schema / generator / preview
- `pedigree_agent_v0` の preview / save
- `agent_scores` を使った保存
- `jra-only` を主軸にした summary / validation
- 地方含む全体 summary は coverage 監視用として残す

### 3.2 Out Of Scope

- Article 連携
- 統括 Prediction
- `strength_score` への統合
- ROI 最適化
- 血統ロマン的な深掘り評価
- より深い pedigree master 導入

## 4. Design Principle

- Feature / Agent / Article / Validation の責務を分ける
- Core DB に保存されている血統情報だけでまず通す
- 最初から高精度な血統理論を押し込まず、比較可能な保存基盤を優先する
- unknown は低評価ではなく評価不能として扱う
- confidence は血統材料の充足度として扱い、予想力そのものとは分ける

## 5. MVP Strategy

本来の設計では `sire_condition_stats / damsire_condition_stats` のような aggregate feature を経由する。
ただし初回 MVP では、先に direct な血統適性評価を入れて、次の状態を作ることを優先する。

- `runner_feature_pedigree`
- `pedigree_agent_v0`
- `agent_scores` 保存
- summary / validation

将来は次の拡張を想定する。

- `sire_condition_stats`
- `damsire_condition_stats`
- より厳密な `condition_key`
- 深い血統 master や系統情報

## 6. Data Sources

MVP では以下のみを使う。

- `horses`
- `entries`
- `races`
- `results`
- 必要に応じて `pedigree_ancestors`

使わないもの。

- 外部 pedigree master
- 系統分類マスタ
- 高度な cross 配合評価
- ROI 最適化用の後知恵的特徴量

## 7. Future Leakage Rule

- 対象 race より前の日付の過去走のみを使う
- 同一 `race_id` の結果は使わない
- MVP では `past_race_date < target_race_date`
- 同日内の細かい発走順制御は後回し

## 8. Feature Design

### 8.1 Saved Columns

- `race_id`
- `horse_id`
- `sire_id`
- `sire_name`
- `broodmare_sire_id`
- `broodmare_sire_name`
- `sire_distance_fit_score`
- `sire_surface_fit_score`
- `sire_course_fit_score`
- `bms_distance_fit_score`
- `bms_surface_fit_score`
- `pedigree_condition_score`
- `sire_sample_count`
- `bms_sample_count`
- `similar_pedigree_runs`
- `pedigree_feature_confidence`
- `feature_version`
- `feature_run_id`
- `created_at`
- `updated_at`

### 8.2 Meaning

- `sire_distance_fit_score`: 父産駒の距離帯適性
- `sire_surface_fit_score`: 父産駒の芝 / ダート適性
- `sire_course_fit_score`: 父産駒のコース適性
- `bms_distance_fit_score`: 母父産駒の距離帯適性
- `bms_surface_fit_score`: 母父産駒の芝 / ダート適性
- `pedigree_condition_score`: 今回条件に対する血統視点の総合補助スコア
- `sire_sample_count`: 父側参照サンプル数
- `bms_sample_count`: 母父側参照サンプル数
- `similar_pedigree_runs`: 類似条件で参照できた過去走数
- `pedigree_feature_confidence`: 血統材料の充足度

## 9. Initial Evaluation Logic

MVP では「この配合がすごい」と断定するのではなく、血統由来の条件傾向があるかを薄く見る。

主な観点:

- 父産駒の距離適性
- 父産駒の芝 / ダート適性
- 父産駒のコースまたは開催場適性
- 母父産駒の距離適性
- 母父産駒の芝 / ダート適性
- サンプル数に基づく confidence

### 9.1 Notes

- 調教や近走内容の評価は含めない
- 血統だけで強い断定はしない
- 血統 score は補助情報として扱う

## 10. Score Construction

スコアは 0-100 を基本とする。

### 10.1 Components

- `sire_distance_component`
- `sire_surface_component`
- `sire_course_component`
- `bms_distance_component`
- `bms_surface_component`
- `sample_confidence_component`

### 10.2 Initial Weights

- sire_distance: `0.30`
- sire_surface: `0.25`
- sire_course: `0.15`
- bms_distance: `0.15`
- bms_surface: `0.10`
- sample_confidence: `0.05`

### 10.3 Principles

- score は「血統材料が今回条件にどれくらい沿うか」を表す補助値とする
- 父側を主軸にしつつ、母父側は補助として扱う
- サンプルが薄い場合は中立値へ縮める
- unknown は `raw_score = NULL` にする

## 11. Confidence Rule

Pedigree confidence は血統材料の充足度であり、サンプルの厚さを主に見る。

初期案:

- `0.0`: 血統情報または参照サンプルがない
- `0.2`: 血統情報はあるがサンプルがかなり薄い
- `0.3`: sire または bms の最小サンプルがある
- `0.5`: sire 条件サンプルが一定数ある
- `0.7`: sire + bms の条件サンプルがある
- `0.8`: sire 条件サンプルが十分ある
- `0.9`: sire + bms ともに十分なサンプルがある

### 11.1 Unknown Handling

unknown は評価不能であり、低評価ではない。

- `raw_score = NULL`
- `normalized_score = NULL`
- `rank = NULL`
- `confidence = 0.0`

## 12. DDL

```sql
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
```

推奨 index:

```sql
CREATE INDEX IF NOT EXISTS idx_runner_feature_pedigree_race
  ON runner_feature_pedigree (race_id);

CREATE INDEX IF NOT EXISTS idx_runner_feature_pedigree_horse
  ON runner_feature_pedigree (horse_id);

CREATE INDEX IF NOT EXISTS idx_runner_feature_pedigree_version
  ON runner_feature_pedigree (feature_version);

CREATE INDEX IF NOT EXISTS idx_runner_feature_pedigree_sire
  ON runner_feature_pedigree (sire_id);

CREATE INDEX IF NOT EXISTS idx_runner_feature_pedigree_bms
  ON runner_feature_pedigree (broodmare_sire_id);
```

## 13. Agent Save Strategy

保存先は既存設計と揃えて `agent_scores` を使う。

- `agent_id = pedigree_agent_v0`
- `prediction_version = pedigree_score_v0.1.0`

今回は `agent_predictions` への印付け保存は行わない。

## 14. Code Layout

### 14.1 Feature

- `src/features/pedigree/schema.py`
- `src/features/pedigree/repository.py`
- `src/features/pedigree/generator.py`

### 14.2 Agent

- `src/agents/prediction/pedigree_agent_v0.py`

### 14.3 Scripts

- `scripts/generate_runner_feature_pedigree.py`
- `scripts/preview_runner_feature_pedigree.py`
- `scripts/run_pedigree_agent_v0.py`
- `scripts/summarize_pedigree_agent_v0.py`

## 15. CLI Plan

### 15.1 Feature Generation

```text
python scripts/generate_runner_feature_pedigree.py ^
  --db-path ... ^
  --start-date 2024-01-01 ^
  --end-date 2024-01-31 ^
  --feature-version feature_v0.4.0 ^
  --feature-run-id pedigree_feature_20240101_20240131_...
```

### 15.2 Feature Preview

```text
python scripts/preview_runner_feature_pedigree.py ^
  --db-path ... ^
  --race-id 2024010606010101 ^
  --feature-version feature_v0.4.0
```

### 15.3 Agent Preview / Save

```text
python scripts/run_pedigree_agent_v0.py ^
  --db-path ... ^
  --start-date 2024-01-01 ^
  --end-date 2024-01-31 ^
  --feature-version feature_v0.4.0 ^
  --prediction-run-id pedigree_score_v0_1_0_20240101_20240131_... ^
  --save
```

### 15.4 Summary

```text
python scripts/summarize_pedigree_agent_v0.py ^
  --db-path ... ^
  --prediction-run-id pedigree_score_v0_1_0_... ^
  --jra-only ^
  --json
```

## 16. Validation View

### 16.1 Feature Summary

- race_count
- runner_count
- feature_count
- unknown_count / unknown_rate
- `sire_sample_count` distribution
- `bms_sample_count` distribution
- `pedigree_feature_confidence` distribution
- fit score の min / max / avg

### 16.2 Agent Summary

- `pedigree_rank_1` 勝率 / 複勝率
- `pedigree_rank_top3` 勝率 / 複勝率
- confidence 帯別成績
- unknown 群の成績
- year 別 coverage / unknown_rate
- `jra-only` と all の切り分け

## 17. Recommended Implementation Order

### Step 1

Core DB の血統関連テーブルとカラムを観察する。

### Step 2

`docs/design/pedigree_agent_v0_design.md` を確定する。

### Step 3

`runner_feature_pedigree` schema / generator / preview を実装する。

### Step 4

2024-01 の小範囲で feature preview を確認する。

### Step 5

`pedigree_agent_v0` preview / save を実装する。

### Step 6

`summarize_pedigree_agent_v0.py` を実装する。

### Step 7

`jra-only` summary を確認する。

## 18. Completion Criteria

次を満たせば Pedigree Agent v0 の MVP 基盤が成立したとみなす。

- `runner_feature_pedigree` を race / horse 単位で保存できる
- future leakage を避けて生成できる
- `pedigree_agent_v0` を `agent_scores` に保存できる
- summary / validation で coverage と confidence を観察できる
- 既存の index / workout / condition と並列比較できる

## 19. Out Of Scope Reminder

この段階ではまだ行わない。

- `strength_score` への統合
- Article 連携
- 統括 Prediction
- ROI 最適化
- 深い pedigree master への拡張

## 20. Future Work

- sire × broodmare_sire の簡易ニックス評価
- 系統分類ベースのニックス評価
- 5代血統表を使ったインブリード / クロス評価
- pedigree master 拡張後の深い血統特徴量
## 21. Immediate Next Task

次は設計書に沿って、Core DB の血統カラム観察と `runner_feature_pedigree` schema / generator の実装に進む。
## 22. MVP Fixed Baseline (v0.1.1)

Pedigree Agent v0 の MVP 基準は以下で固定する。

- `feature_version = feature_v0.4.1`
- `prediction_version = pedigree_score_v0.1.1`
- `feature_run_id = pedigree_feature_20160101_20260708_20260710_v041`
- `prediction_run_id = pedigree_score_v0_1_1_20160101_20260708_20260710`

### 22.1 Adopted Rule Changes

- `0.9` 条件を厳格化した
  - 旧: `sire_condition_count >= 8 and bms_condition_count >= 5`
  - 新: `sire_condition_count >= 10 and bms_condition_count >= 6 and similar_pedigree_runs >= 12`
- `0.8` / `0.7` 条件も軽く厳格化した
- sample shrink の閾値を引き上げた
  - sire_distance: `8 -> 12`
  - sire_surface: `10 -> 14`
  - sire_course: `6 -> 10`
  - bms_distance: `6 -> 10`
  - bms_surface: `8 -> 12`
- 目的は、confidence の階層化を少し増やしつつ、大標本血統の上振れを軽く抑えること

### 22.2 Full-Range Result Summary

対象期間:

- `2016-01-01` 〜 `2026-07-08`

all summary:

- race_count: `57,706`
- horse_count: `721,124`
- scored_count: `648,625`
- unknown_count / unknown_rate: `72,499 / 10.05%`
- raw_score min / max / avg: `28.390 / 81.672 / 49.2159`
- normalized_score min / max / avg: `0.0 / 100.0 / 54.2361`
- confidence_distribution:
  - `0.0 = 71,984`
  - `0.3 = 32,190`
  - `0.5 = 7,323`
  - `0.7 = 14,328`
  - `0.8 = 12,075`
  - `0.9 = 583,224`
- pedigree_rank_1: 勝率 `14.10%` / 複勝率 `34.82%`
- pedigree_rank_top3: 勝率 `12.06%` / 複勝率 `32.01%`

jra-only summary:

- race_count: `36,521`
- horse_count: `509,377`
- scored_count: `506,839`
- unknown_count / unknown_rate: `2,538 / 0.50%`
- raw_score min / max / avg: `28.390 / 78.362 / 48.6036`
- normalized_score min / max / avg: `0.0 / 100.0 / 54.7909`
- confidence_distribution:
  - `0.0 = 2,078`
  - `0.3 = 29,846`
  - `0.5 = 6,354`
  - `0.7 = 12,844`
  - `0.8 = 10,614`
  - `0.9 = 447,641`
- pedigree_rank_1: 勝率 `10.96%` / 複勝率 `29.42%`
- pedigree_rank_top3: 勝率 `10.03%` / 複勝率 `28.00%`

yearly coverage / unknown_rate の要点:

- jra-only では `2016` 〜 `2024` でほぼ `99%` 前後の高い coverage を維持
- `2025` でも coverage `98.44%`
- `2026` でも coverage `96.98%`
- `2026` の unknown_rate は `3.02%` まで上がるが、直近世代の血統蓄積不足によるもので、v0.1.0 比で悪化はしていない
- all では地方・対象外が混ざるため unknown が増えるので、評価主軸は引き続き `jra-only` とする

### 22.3 Comparison Against v0.1.0

- jra-only unknown_rate は `0.50%` を維持
- all unknown_rate も `10.05%` を維持
- raw_score max は低下
  - all: `83.838 -> 81.672`
  - jra-only: `82.641 -> 78.362`
- confidence `0.9` の張り付きは少し緩和
  - all: `592,205 -> 583,224`
  - jra-only: `455,542 -> 447,641`
- `0.5` / `0.8` の厚みが増えた
- pedigree_rank_1 / top3 の成績はほぼ維持

### 22.4 Interpretation of v0.1.1

- JRA 限定では coverage が非常に高く、Pedigree Agent の基盤として十分使える
- confidence は血統材料の厚さを表すものであり、予想力そのものではない
- `0.9` はまだ多いが、v0.1.0 より階層化された
- raw_score の上振れは少し抑制された
- rank 成績は維持されており、補助 Agent としての性格は崩れていない
- Pedigree Agent v0.1.1 は、父・母父ベースの MVP として成立している

### 22.5 Remaining Issues

- confidence `0.9` はまだ多め
- sire / bms の大標本血統に寄りやすい傾向は残る
- ニックス、インブリード、系統分類は Future Work のまま
- `runner_feature_pedigree` の全期間生成は数時間規模で重い
- 将来は増分生成、キャッシュ、集計の再利用を検討する

### 22.6 Still Out of Scope

- `strength_score` への統合
- Article 連携
- 統括 Prediction
- ROI 最適化
## Specialist Article Compatibility (2026-07-12)

`pedigree_agent_v0` now supports standalone specialist article generation.

Implemented behavior:

- Saves both `agent_scores` and `agent_predictions`.
- Uses `agent_predictions.mark` for pedigree-specific marks.
- Stores generic article-compatible metadata:
  - `strength_score` = pedigree score
  - `strength_rank` = pedigree rank
  - `normalized_score`
  - `feature_confidence`
- Stores pedigree-specific metadata in `metadata_json`:
  - `pedigree_score`
  - `pedigree_rank`
  - `sire_name`
  - `broodmare_sire_name`
  - `sire_distance_fit_score`
  - `sire_surface_fit_score`
  - `sire_course_fit_score`
  - `bms_distance_fit_score`
  - `bms_surface_fit_score`
  - `pedigree_condition_score`
  - `sire_sample_count`
  - `bms_sample_count`
  - `similar_pedigree_runs`
  - `pedigree_feature_confidence`
- Article preview can be generated with `--agent-id pedigree_agent_v0`.

Interpretation:

- This is a specialist pedigree opinion, not the integrated final prediction.
- `strength_score` is an article-compatible generic field and means pedigree score in this context.
- Nicks, inbreeding, and family-line classification remain future work.
- The supervisor / integrated prediction remains future work.
