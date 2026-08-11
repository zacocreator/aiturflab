# DBデータ棚卸し

この文書は、`E:\jravan\jravan.db` に

- 現在入っているデータ
- スキーマ上は用意しているデータ
- 今後入れる想定のデータ

を整理した台帳です。  
各項目について、何を保存するか、どう取り込むか、どう生成するかを明示します。

## 目的

今後の方針としては、以下の順に整理する。

1. 生データを安定して保持する
2. 実走結果に対する指数を DB に保持する
3. 予想用特徴量を必要に応じて保持する
4. Agent 単体予想や総合予想を後段で扱えるようにする

## レイヤ定義

### Layer 0: 生データ

JV-Link / JRA-VAN から取得し、C# バッチで正規化して SQLite に保存するデータ。

### Layer 1: 実走結果派生

`results` にひもづく、実際に走ったタイムや着差から作る指数。  
将来の予想で再利用する前提の派生データ。

### Layer 2: 予想用特徴量 / 中間計算

対象レース以前の履歴を使って、予想時点で組み立てる特徴量。  
現状は Python で生成。常設保存の対象ではなく、検証用または一時キャッシュ扱い。

### Layer 3: Agent / 予想出力

各 Agent のスコア、単体順位、総合順位など。  
現状は試験段階で、本採用対象ではない。

## 採用状態

状態は以下で表す。

- `active`
  - 現在運用中
- `prepared`
  - スキーマやコードはあるが、本運用には未採用
- `planned`
  - 方針のみ決まっていて未実装
- `hold`
  - 当面使わない

## 一覧

| layer | table / data | status | 内容 | 取り込み / 生成方法 |
|---|---|---|---|---|
| 0 | `races` | `active` | レース基本情報 | JV-Link `RA` を C# batch で正規化して `UPSERT` |
| 0 | `race_laps` | `active` | ラップ時系列 | JV-Link レースラップを C# batch で正規化 |
| 0 | `race_pace_metrics` | `active` | `first3f`, `last3f` など | JV-Link レースペース情報を C# batch で正規化 |
| 0 | `horses` | `active` | 馬基本情報、父母父など | JV-Link `UM` を C# batch で正規化 |
| 0 | `pedigree_ancestors` | `active` | 祖先情報 | JV-Link `UM` の血統情報を C# batch で正規化 |
| 0 | `entries` | `active` | 出馬表情報 | JV-Link `SE` を C# batch で正規化 |
| 0 | `results` | `active` | 着順、走破タイム、着差、上がり | JV-Link `SE` / `RA` 由来を C# batch で正規化 |
| 0 | `body_weights` | `active` | 馬体重発表 | JV-Link `WH` を C# batch で正規化 |
| 0 | `workouts` | `active` | 調教ラップ | JV-Link `HC` / `WC` を C# batch で正規化 |
| 0 | `payouts` | `active` | 払戻 | JV-Link `HR` を C# batch で正規化 |
| 0 | `checkpoints` | `active` | 同期進捗 | C# batch の内部管理 |
| 0 | `odds_snapshots` | `hold` | オッズ時系列 | スキーマはあるが通常同期では使わない |
| 1 | `time_index_baselines` | `planned` | 条件別の基準時計キャッシュ | `results` と `races` から条件単位で Python 生成して保存する想定 |
| 1 | `result_time_index_scores` | `planned` | 実走結果に対するタイム指数 | `results` と過去レース参照から Python で生成して保存する想定 |
| 2 | `feature_runs` | `prepared` | 特徴量キャッシュ実験のメタ情報 | Python `store-features` 実行時に保存 |
| 2 | `runner_feature_core` | `prepared` | 共通特徴量キャッシュ | Python `build_feature_frame()` の出力を検証用に保存 |
| 2 | `runner_feature_time_index` | `prepared` | タイム指数用特徴量キャッシュ | Python `build_feature_frame()` の出力を検証用に保存 |
| 2 | `runner_feature_condition` | `hold` | 条件実績集計。時点依存のため常設保存しない方針 | 必要なら Python 側で一時生成 |
| 2 | `runner_feature_pedigree` | `prepared` | 血統特徴量キャッシュ | Python `build_feature_frame()` の出力を検証用に保存 |
| 2 | `runner_feature_workout` | `prepared` | 調教特徴量キャッシュ | Python `build_feature_frame()` の出力を検証用に保存 |
| 3 | `agent_scores` | `prepared` | Agent スコア生結果キャッシュ | Python `score-stored-features` で検証用に保存可能 |
| 3 | `agent_predictions` | `prepared` | Agent 単体順位・印キャッシュ | Python `score-stored-features` で検証用に保存可能 |
| 3 | `prediction_results` | `prepared` | 総合順位・印キャッシュ | Python 側で保存可能だが本採用前 |

補足:

- `runner_feature_condition` はスキーマとコードはあるが、本採用対象からは外す
- 条件実績集計は DB の固定事実ではなく、Agent 側の都度計算に寄せる
- 残る `runner_feature_*` と `agent_*` も、現時点では検証用キャッシュとして扱う

## 生データの取り込み方法

### 入口

- 実行主体: C# batch
- 主コマンド:
  - `init-db`
  - `sync`
  - `sync-range`
  - `sync-entries`

### 取り込み経路

```text
JV-Link
  -> C# parser / normalizer
  -> SQLite UPSERT
```

### 主な対応関係

| JV-Link record / dataspec | 主な保存先 |
|---|---|
| `RA` | `races` |
| `SE` | `entries`, `results` |
| `UM` | `horses`, `pedigree_ancestors` |
| `WH` | `body_weights` |
| `HC`, `WC` | `workouts` |
| `HR` | `payouts` |

### 現在の基本運用

- キャッシュ: `E:\jravan\cache`
- DB: `E:\jravan\jravan.db`
- 通常同期: `sync --mode incremental`
- 履歴同期: `sync-range`

## 生データテーブル詳細

ここでは「レース基本情報に何が入るのか」のような疑問に答えるため、主要テーブルの列内容を整理する。

### `races`

レース基本情報テーブル。  
1レースにつき1行。

| column | 内容 |
|---|---|
| `race_id` | レース識別子。年月日・場・回・日・R を含むキー |
| `date` | 開催日 |
| `course_code` | 場コード |
| `course_name` | 場名。例: `Tokyo`, `Kyoto`, `Hakodate` |
| `race_no` | その日の何Rか |
| `race_name` | レース名。一般戦では `UNKNOWN RACE` になる場合あり |
| `distance` | 距離。単位はメートル |
| `surface` | 芝 / ダート / 障害などのコードまたは値 |
| `turn` | 右回り / 左回り / 直線 などの区分 |
| `weather` | 天候 |
| `track_condition` | 馬場状態。良 / 稍重 / 重 / 不良 など |
| `class_name` | クラス名または条件コード由来の値 |
| `post_time` | 発走時刻 |
| `field_size` | 頭数 |
| `fetched_at` | 取得日時 |

補足:

- 「レース基本情報」は現状この範囲を指す
- `race_name` と `class_name` は今後の再取り込みで改善余地あり

### `entries`

出馬表テーブル。  
1レース1頭につき1行。

| column | 内容 |
|---|---|
| `race_id` | 対象レース |
| `horse_id` | 馬識別子 |
| `frame_no` | 枠番 |
| `horse_no` | 馬番 |
| `jockey_name` | 騎手名 |
| `jockey_code` | 騎手コード |
| `trainer_name` | 調教師名 |
| `trainer_code` | 調教師コード |
| `age` | 年齢 |
| `sex_code` | 性別コード |
| `carried_weight` | 斤量 |
| `body_weight` | 馬体重。出馬表時点または後補完値を含む |
| `body_weight_diff` | 馬体重増減 |
| `apprentice_code` | 減量区分などのコード |
| `blinkers` | ブリンカー有無 |
| `running_style_code` | 脚質コード |
| `mining_prediction_time` | JRA-VAN 側の予測タイム系項目 |
| `mining_prediction_rank` | JRA-VAN 側の予測順位系項目 |
| `mining_prediction_confidence_plus` | JRA-VAN 側の予測補助値 |
| `mining_prediction_confidence_minus` | JRA-VAN 側の予測補助値 |
| `status` | 出走状態 |
| `fetched_at` | 取得日時 |

補足:

- `mining_prediction_*` は JRA-VAN 由来の別系統データで、自前 Agent の指数ではない
- `entries` は「走る前の情報」の中核

### `results`

確定結果テーブル。  
1レース1頭につき1行。

| column | 内容 |
|---|---|
| `race_id` | 対象レース |
| `horse_id` | 馬識別子 |
| `finish_position` | 着順 |
| `finish_time` | 走破タイム。JV-Link 形式の文字列 |
| `margin` | 着差 |
| `corner_order` | 通過順 |
| `last3f` | 上がり3F |
| `popularity` | 人気順 |
| `win_odds` | 単勝オッズ |
| `payout_status` | 払戻確定状況などの状態 |
| `fetched_at` | 取得日時 |

補足:

- 今ほしい「実際に走った結果に対する指数」は、この `results` を元に生成する
- 現状 `results` 自体には `time_index_score` は入っていない

### `horses`

馬マスタ。  
1頭につき1行。

| column | 内容 |
|---|---|
| `horse_id` | 馬識別子 |
| `horse_name` | 馬名 |
| `sex` | 性別 |
| `birth_year` | 生年 |
| `trainer_name` | 調教師名 |
| `owner_name` | 馬主名 |
| `breeder_name` | 生産者名 |
| `sire_name` | 父名 |
| `dam_name` | 母名 |
| `damsire_name` | 母父名 |
| `fetched_at` | 取得日時 |

### `pedigree_ancestors`

血統祖先テーブル。  
1頭に対して祖先番号ごとに複数行。

| column | 内容 |
|---|---|
| `horse_id` | 馬識別子 |
| `ancestor_index` | 祖先番号 |
| `ancestor_registration_number` | 血統登録番号 |
| `ancestor_name` | 祖先名 |
| `fetched_at` | 取得日時 |

補足:

- 現状は `horses` の父・母・母父補完にも使う
- `ancestor_index=1` 父、`2` 母、`5` 母父として使っている

### `body_weights`

馬体重発表テーブル。  
1レース1頭につき1行。

| column | 内容 |
|---|---|
| `race_id` | 対象レース |
| `horse_id` | 馬識別子。取れない場合あり |
| `horse_no` | 馬番 |
| `horse_name` | 馬名 |
| `body_weight` | 馬体重 |
| `body_weight_diff` | 増減 |
| `fetched_at` | 取得日時 |

### `workouts`

調教テーブル。  
1本の追い切りにつき1行。

| column | 内容 |
|---|---|
| `training_type` | 坂路 / ウッド などの種別 |
| `horse_id` | 馬識別子 |
| `training_date` | 調教日 |
| `training_time` | 調教時刻 |
| `training_center` | トレセン等 |
| `course` | 調教コース |
| `course_around` | 右回り / 左回り等 |
| `total_10f` - `total_2f` | 区間までの累計時計 |
| `lap_10f` - `lap_1f` | 各ラップ |
| `fetched_at` | 取得日時 |

補足:

- 実際の特徴量では主に `training_date`, `lap_1f` を使っている

### `race_pace_metrics`

レース全体の前後半ペース要約。

| column | 内容 |
|---|---|
| `race_id` | 対象レース |
| `first3f` | 前半3F |
| `first4f` | 前半4F |
| `last3f` | 後半3F |
| `last4f` | 後半4F |
| `fetched_at` | 取得日時 |

### `payouts`

払戻テーブル。

| column | 内容 |
|---|---|
| `bet_type` | 券種 |
| `race_id` | 対象レース |
| `selection_key` | 組み合わせキー |
| `payout` | 払戻金 |
| `fetched_at` | 取得日時 |

### `odds_snapshots`

オッズ時系列テーブル。

| column | 内容 |
|---|---|
| `bet_type` | 券種 |
| `race_id` | 対象レース |
| `selection_key` | 組み合わせキー |
| `horse_id`, `horse_id_1`, `horse_id_2`, `horse_id_3` | 対象馬識別子 |
| `win_odds`, `place_odds_min`, `place_odds_max`, `odds` | オッズ値 |
| `captured_at` | 取得時刻 |

補足:

- スキーマはあるが、現運用では使わない

## 実走結果派生データの生成方法

### 目標

まず本採用したいのは、各 `results` 行に対して

- その馬がそのレースで出した走破タイム
- そのレース条件に対する基準時計
- 着差と上がりを含む実走指数

を保存すること。

あわせて、条件別の基準時計を別テーブルに保持し、指数計算時に再利用できる形にする。

### 想定保存先 1

- `time_index_baselines`

### 想定主キー 1

- `(course_name, distance, surface, track_condition, feature_version)`

### 想定生成元 1

- `results`
- `races`

### 想定内容 1

- 条件キーごとの `baseline_seconds`
- その基準時計を作るのに使った `sample_count`
- 集計対象期間の `from_date`, `to_date`
- `feature_version`
- `computed_at`

### 役割

- 指数計算時に毎回 `results` 全体から基準時計候補を探し直さないようにする
- 「今回どの条件基準を使ったか」を後から追えるようにする

### 想定保存先 2

- `result_time_index_scores`

### 想定主キー 2

- `(race_id, horse_id, feature_version)`

### 想定生成元 2

- `results`
- `races`
- 必要に応じて `entries`

### 想定生成ロジック

Python 側の現行ロジックを基準に、各 `results` 行へ以下を付与する。

- `finish_seconds`
  - `results.finish_time` を秒へ変換
- `race_last3f_mean`
  - 同一レースの平均上がり
- `last3f_rank`
  - 同一レースでの上がり順位
- `baseline_seconds`
  - 対象レース以前のレースから探索した基準時計
- `base_time_score`
- `margin_score`
- `final_3f_score`
- `time_index_score`
- `time_index_confidence`

### 生成タイミング

- `results` が確定した後
- 日次または期間指定で再計算可能にする

### 現在の状態

- スキーマ定義は追加済み
- まだ DB には未作成、未投入
- ここが次の本命作業

## 予想用特徴量の生成方法

### 実装場所

- `src/keiba_mvp/features.py`

### 生成元

- `races`
- `horses`
- `entries`
- `results`
- `body_weights`
- `pedigree_ancestors`
- `workouts`
- `race_pace_metrics`

### 現在の役割

予想対象行ごとに、対象レース以前の履歴を見て以下を作る。

- 近走成績
- 距離 / コース / 馬場適性
- 条件経験
- 血統材料
- 調教材料
- タイム指数中間値

### 現在の保存状態

- Python から `runner_feature_*` へ保存可能
- ただし、これは「予想時点の特徴量」であり、本当に先に固定すべき層かは再検討中
- 今後は `result_time_index_scores` を先に整え、その上で必要性を判断する

## 元データ -> 特徴量 -> 利用 Agent 対応

ここでは「どの元データから何を作り、どの Agent が使うか」を大づかみに整理する。  
細かい計算式は `feature-calculation-current.md` を参照する。

| 区分 | 主な元データ | 主な特徴量 / 派生値 | 主に使う Agent |
|---|---|---|---|
| 共通ベース | `results`, `entries`, `races` | `n_past_races`, `recent_form_score`, `weight_adjustment`, `layoff_score`, `days_since_last`, `running_style_category`, `front_pressure`, `style_advantage_score` | ベーススコア, `pace`, `chief` |
| 距離・コース・馬場適性 | `results`, `races` | `distance_fit_score`, `course_fit_score`, `going_fit_score`, `distance_samples`, `course_samples`, `going_samples` | ベーススコア, `course_going`, `chief` |
| 条件経験 | `results`, `races` | `course_experience_count`, `distance_band_experience_count`, `surface_experience_count`, `going_experience_count`, `same_condition_runs`, `similar_condition_runs` | `course_going`, `chief` |
| タイム指数用 | `results`, `races`, `race_pace_metrics` | `finish_seconds`, `race_last3f_mean`, `last3f_rank`, `base_time_score`, `margin_score`, `final_3f_score`, `race_level_score`, `time_index_recent_runs`, `time_index_baseline_samples`, `time_index_final3f_runs` | `time_index`, `chief` |
| ペース補助 | `results`, `race_pace_metrics`, `entries` | `recent_last3f_score`, `recent_pace_delta`, `running_style_category`, `front_pressure`, `style_advantage_score` | `pace`, ベーススコア, `chief` |
| 血統 | `horses`, `pedigree_ancestors`, `results`, `races` | `pedigree_ancestor_count`, `has_sire_name`, `has_damsire_name`, `sire_condition_sample_count`, `sire_distance_band_sample_count`, `sire_surface_sample_count`, `sire_going_sample_count`, `damsire_condition_sample_count`, `damsire_distance_band_sample_count`, `damsire_surface_sample_count` | `pedigree`, `chief` |
| 調教 | `workouts` | `workout_recent_count`, `workout_days_since`, `workout_best_last1f`, `workout_has_recent` | `workout`, `chief` |

### 使い分けの見方

- `元データ`
  - JV-Link / JRA-VAN からそのまま取り込むか、ほぼそのまま正規化した値
- `特徴量 / 派生値`
  - 予想時点または指数計算時点で Python が組み立てる値
- `主に使う Agent`
  - その特徴量を直接スコア化する主体

## Agent別の参照イメージ

### `time_index`

- 主に使う元データ
  - `results`, `races`, `race_pace_metrics`
- 主に使う特徴量
  - `base_time_score`
  - `margin_score`
  - `final_3f_score`
  - `time_index_recent_runs`
  - `time_index_baseline_samples`
  - `time_index_final3f_runs`

### `course_going`

- 主に使う元データ
  - `results`, `races`
- 主に使う特徴量
  - `same_condition_runs`
  - `similar_condition_runs`
  - `course_experience_count`
  - `distance_band_experience_count`
  - `surface_experience_count`
  - `going_experience_count`

### `pedigree`

- 主に使う元データ
  - `horses`, `pedigree_ancestors`, `results`, `races`
- 主に使う特徴量
  - `sire_condition_sample_count`
  - `sire_distance_band_sample_count`
  - `sire_surface_sample_count`
  - `sire_going_sample_count`
  - `damsire_condition_sample_count`
  - `damsire_distance_band_sample_count`
  - `damsire_surface_sample_count`

### `workout`

- 主に使う元データ
  - `workouts`
- 主に使う特徴量
  - `workout_recent_count`
  - `workout_days_since`
  - `workout_best_last1f`
  - `workout_has_recent`

### `pace`

- 主に使う元データ
  - `results`, `race_pace_metrics`, `entries`
- 主に使う特徴量
  - `recent_last3f_score`
  - `recent_pace_delta`
  - `running_style_category`
  - `front_pressure`
  - `style_advantage_score`

## Agent / 予想出力の生成方法

### 実装場所

- `src/keiba_mvp/agents/*`
- `src/keiba_mvp/multi_agent.py`

### 生成元

- `runner_feature_*` またはメモリ上の `feature_frame`
