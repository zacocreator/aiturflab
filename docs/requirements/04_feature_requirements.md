# Feature Requirements

## 1. 目的

本ドキュメントでは、本システムにおける Feature Data の要件を定義する。

Feature Data は、Core Database に保持された競馬の基本事実をもとに、予想・分析・検証で利用するために生成される派生データである。

本フェーズの目的は、各予想エージェントが利用する特徴量、指数、補正値、適性スコア、傾向データの責務と分類を明確にすることである。

本ドキュメントでは、Feature Data の定義、Core Database との違い、Feature の種類、生成方針、保存方針、予想エージェントとの関係を定義する。

---

## 2. Feature Data の定義

Feature Data とは、Core Database に保存された競馬の基本事実をもとに、予想や分析に利用しやすい形へ変換した派生データである。

Core Database が「実際に記録された競馬の事実」を保持する層であるのに対し、Feature Data は「その事実をどう評価するか」を扱う層である。

たとえば、以下は Core Database のデータである。

- 走破タイム
- 着順
- 着差
- 上がり3F
- 距離
- 馬場状態
- 枠番
- 馬番
- 斤量
- 馬体重
- 血統
- ラップ

一方で、以下は Feature Data である。

- タイム指数
- 近走評価スコア
- 距離適性スコア
- コース適性スコア
- 馬場適性スコア
- 血統適性スコア
- 展開利スコア
- 斤量補正
- 休み明け補正
- 調教評価スコア
- 種牡馬ごとの条件傾向
- 騎手ごとのコース傾向
- 枠順ごとの有利不利傾向

Feature Data は、予想エージェントが各自のメソッドで評価を行うための材料として利用する。

---

## 3. Feature Data の基本思想

Feature Data は、すべてを同じ粒度で管理しない。

本システムでは、Feature Data を以下の3段階に分けて管理する。

1. Result Feature
2. Aggregate Feature
3. Runner Feature

それぞれの役割は以下の通りである。

```text
Core Database
  ↓
Result Feature
  ↓
Aggregate Feature
  ↓
Runner Feature
  ↓
Prediction Agent
```

ただし、Runner Feature は Result Feature や Aggregate Feature だけでなく、Core Database も直接参照して生成してよい。

```text
Core Database
 ├─ Result Feature
 ├─ Aggregate Feature
 └─ Runner Feature
        ↓
 Prediction Agent
```

Feature Data の目的は、Core Database にある事実を、予想エージェントが判断しやすい評価材料へ変換することである。

---

## 4. Feature Data の3分類

### 4.1 Result Feature

Result Feature は、過去の1走ごとの結果を評価した Feature である。

これは、レース後に確定した結果をもとに生成する。

例：

- ある馬がそのレースでどれくらい良いタイムを出したか
- 着差をどう評価するか
- 上がり3Fをどう評価するか
- そのレースのレベルをどう評価するか

主な Feature 例：

- finish_seconds
- baseline_seconds
- base_time_score
- margin_score
- final_3f_score
- race_level_score
- time_index_score
- time_index_confidence

保存先候補：

- result_time_index_scores

Result Feature は、過去走の評価として、将来の予想に再利用される。

たとえば、前走の `time_index_score` は、次走の指数予想や近走評価で利用する。

### 4.2 Aggregate Feature

Aggregate Feature は、複数の過去レースや過去出走結果を集計して作る傾向データである。

これは、特定の予想対象レースに直接紐づくものではなく、種牡馬、騎手、調教師、コース、枠順、脚質などの単位で傾向を保持する。

例：

- この種牡馬は芝1600mが得意
- この騎手は東京芝で成績が良い
- このコースは内枠が有利
- この条件は逃げ馬が残りやすい
- この調教師は休み明けが強い

主な Feature 例：

- sire_condition_stats
- damsire_condition_stats
- jockey_course_stats
- trainer_course_stats
- course_bias_stats
- frame_bias_stats
- running_style_bias_stats
- race_condition_stats

Aggregate Feature は、予想対象レースの Runner Feature を生成する際に参照される。

たとえば、種牡馬ごとの条件傾向は `sire_condition_stats` として保持し、予想時には `runner_feature_pedigree` に今回条件への適性スコアとして反映する。

### 4.3 Runner Feature

Runner Feature は、予想対象レースに出走する各馬に対して作る Feature である。

これは、最終的に各予想エージェントが参照する主な入力データとなる。

例：

- 今回のA馬は近走内容が良い
- 今回のB馬は距離が合いそう
- 今回のC馬は父の傾向的にこの条件が合いそう
- 今回のD馬は展開利を受けそう
- 今回のE馬は休み明けが不安

主な Feature 例：

- runner_feature_core
- runner_feature_time_index
- runner_feature_condition
- runner_feature_pedigree
- runner_feature_workout
- runner_feature_pace
- runner_feature_race_trend

Runner Feature は、基本的に `race_id + horse_id + feature_version` に紐づける。

Runner Feature は「今回のレースにおけるこの馬の特徴量」であるため、同じ馬でもレースが変われば値が変わる。

---

## 5. Feature Data の責務

Feature Data の主な責務は以下とする。

- Core Database の事実情報を予想に利用しやすい形へ変換する
- 過去の1走ごとの評価を Result Feature として保持する
- 複数レースの傾向を Aggregate Feature として保持する
- 予想対象レースごとの各馬の特徴量を Runner Feature として生成する
- 各予想エージェントが参照する特徴量を提供する
- 予想対象レース時点で利用可能な情報だけを使って特徴量を生成する
- 特徴量の生成条件やバージョンを管理できるようにする
- 検証時に、どの特徴量を用いて予想したか追跡できるようにする
- 特徴量の追加・変更・再計算に対応できるようにする

Feature Data は、予想エージェントの最終判断そのものではない。

Feature Data は、あくまで予想エージェントが判断するための入力データである。

---

## 6. Core Database との境界

Core Database と Feature Data は、以下の基準で分離する。

- 実際に記録された事実は Core Database
- 事実から計算・評価・推定した値は Feature Data
- 予想エージェントの判断結果は Prediction Data

例として、以下のように整理する。

| データ | 分類 |
| --- | --- |
| 走破タイム | Core Database |
| 着差 | Core Database |
| 上がり3F | Core Database |
| 距離 | Core Database |
| 馬場状態 | Core Database |
| 斤量 | Core Database |
| タイム指数 | Feature Data |
| 種牡馬ごとの条件傾向 | Feature Data |
| 距離適性スコア | Feature Data |
| コース適性スコア | Feature Data |
| 馬場適性スコア | Feature Data |
| 展開利スコア | Feature Data |
| 予想印 | Prediction Data |
| Agent スコア | Prediction Data |
| 買い目 | Prediction Data |

Feature Data は、Core Database から生成される派生データであり、Core Database そのものには含めない。

---

## 7. 主な Feature グループ

Feature Data は、予想エージェントの専門領域に合わせてグループ化する。

### 7.1 共通 Feature

複数の予想エージェントが共通して利用する基本的な特徴量である。

例：

- n_past_races
- recent_form_score
- days_since_last
- layoff_score
- weight_adjustment
- body_weight_change_score
- running_style_category

主な利用先：

- 統括さん
- 指数予想屋さん
- 得意条件予想屋さん
- 展開予想屋さん

### 7.2 タイム指数 Feature

走破タイム、着差、上がり、レース条件などをもとに生成する特徴量である。

例：

- finish_seconds
- baseline_seconds
- base_time_score
- margin_score
- final_3f_score
- race_level_score
- time_index_score
- time_index_recent_runs
- time_index_baseline_samples
- time_index_confidence

主な利用先：

- 指数予想屋さん
- 統括さん

### 7.3 条件適性 Feature

コース、距離、馬場、開催場、季節、ローテーションなどへの適性を評価する特徴量である。

例：

- distance_fit_score
- course_fit_score
- going_fit_score
- surface_fit_score
- distance_samples
- course_samples
- going_samples
- course_experience_count
- distance_band_experience_count
- surface_experience_count
- going_experience_count
- same_condition_runs
- similar_condition_runs

主な利用先：

- 得意条件予想屋さん
- 統括さん

### 7.4 血統 Feature

血統情報と過去成績をもとに、距離・馬場・条件への血統的な傾向を評価する特徴量である。

血統 Feature は、Aggregate Feature と Runner Feature の組み合わせで扱う。

たとえば、種牡馬ごとの条件傾向は Aggregate Feature として保持し、今回出走する馬に対しては Runner Feature として適性スコアに変換する。

Aggregate Feature 例：

- sire_condition_stats
- damsire_condition_stats
- sire_distance_band_stats
- sire_surface_stats
- sire_going_stats

Runner Feature 例：

- pedigree_ancestor_count
- has_sire_name
- has_damsire_name
- sire_condition_score
- sire_distance_band_score
- sire_surface_score
- sire_going_score
- damsire_condition_score
- damsire_distance_band_score
- damsire_surface_score

主な利用先：

- 血統ロマン派さん
- 統括さん

### 7.5 調教 Feature

調教データをもとに、近況や状態面を評価する特徴量である。

例：

- workout_recent_count
- workout_days_since
- workout_best_last1f
- workout_has_recent
- workout_last1f_score

主な利用先：

- 調教評価を扱う予想エージェント
- 統括さん

※ 調教専門の予想キャラクターを設けるかどうかは、Prediction Agent Requirements で定義する。

### 7.6 ペース・展開 Feature

脚質、通過順、ラップ、枠順、逃げ先行馬の数などをもとに、想定される展開を評価する特徴量である。

例：

- recent_last3f_score
- recent_pace_delta
- running_style_category
- front_pressure
- style_advantage_score
- expected_pace_type
- expected_position_group
- pace_bias_score

主な利用先：

- 展開予想屋さん
- レース傾向予想屋さん
- 統括さん

### 7.7 レース傾向 Feature

同条件レースの過去傾向をもとに、枠順・脚質・人気・配当傾向を評価する特徴量である。

レース傾向 Feature は、Aggregate Feature と Runner Feature の組み合わせで扱う。

Aggregate Feature 例：

- race_condition_stats
- frame_bias_stats
- running_style_bias_stats
- favorite_reliability_stats
- payout_tendency_stats

Runner Feature 例：

- frame_bias_score
- running_style_bias_score
- favorite_reliability_score
- upset_likelihood_score
- same_condition_race_count

主な利用先：

- レース傾向予想屋さん
- 統括さん

---

## 8. Feature 生成時の基本ルール

### 8.1 予想時点より未来の情報を使わない

予想時点 Feature を生成する際は、対象レースより後の情報を使用してはならない。

対象レースの結果、払戻、確定ラップ、確定人気などは、予想時点 Feature には使用しない。

### 8.2 対象レース以前の履歴のみを使う

予想対象馬の過去走や条件実績を集計する場合、対象レース以前のデータのみを利用する。

Aggregate Feature を利用する場合も、対象レース時点より未来の情報を含む集計を使用してはならない。

### 8.3 集計 Feature には集計範囲を持たせる

Aggregate Feature には、どの期間のデータをもとに集計したかを追跡できる情報を持たせる。

主な管理項目：

- from_date
- to_date
- sample_count
- feature_version
- computed_at

特に `to_date` は重要である。

`to_date` により、その Feature がどの時点までの情報を使って作られたものかを判断できる。

### 8.4 Feature Version を管理する

特徴量の計算方法は将来的に変更される可能性があるため、Feature にはバージョンを持たせる。

Feature Version により、以下を追跡できるようにする。

- どの計算ロジックで生成されたか
- いつ生成されたか
- どの予想で使用されたか
- 再計算が必要かどうか

### 8.5 再計算可能にする

Feature Data は Core Database から再計算可能であることが望ましい。

特徴量の計算方法を変更した場合でも、過去データをもとに再生成できる構成を目指す。

### 8.6 欠損値を明示的に扱う

過去走不足、血統情報不足、調教データ不足などにより Feature が作れない場合は、欠損値として明示的に扱う。

欠損を単純にゼロとして扱うか、未知として扱うかは Feature ごとに定義する。

---

## 9. Feature の保存方針

Feature Data は、すべてを常設保存する必要はない。

Feature の性質に応じて、以下のいずれかで扱う。

### 9.1 常設保存する Feature

再利用頻度が高く、計算コストが大きい Feature は保存対象とする。

例：

- time_index_baselines
- result_time_index_scores
- sire_condition_stats
- course_bias_stats

### 9.2 キャッシュとして保存する Feature

予想時点で生成され、検証や再現性のために一時的に保持したい Feature はキャッシュとして保存してよい。

例：

- runner_feature_core
- runner_feature_time_index
- runner_feature_pedigree
- runner_feature_workout
- runner_feature_pace

### 9.3 都度生成する Feature

時点依存が強く、保存すると誤用のリスクが高い Feature は、必要に応じて都度生成する。

例：

- 対象レース時点の条件実績集計
- 対象レース時点の過去走集計
- 一部の展開予想用中間値

保存する場合は、対象レース、生成日時、Feature Version、集計対象期間を必ず紐づける。

---

## 10. 主な Feature 保存先候補

### 10.1 Result Feature 系

#### time_index_baselines

条件別の基準時計を保持する。

主な内容：

- course_name
- distance
- surface
- track_condition
- baseline_seconds
- sample_count
- from_date
- to_date
- feature_version
- computed_at

#### result_time_index_scores

各レース結果に対するタイム指数を保持する。

主な内容：

- race_id
- horse_id
- finish_seconds
- baseline_seconds
- base_time_score
- margin_score
- final_3f_score
- time_index_score
- time_index_confidence
- feature_version
- computed_at

### 10.2 Aggregate Feature 系

#### sire_condition_stats

種牡馬ごとの条件傾向を保持する。

主な内容：

- sire_name
- condition_key
- surface
- distance_band
- track_condition
- course_name
- sample_count
- win_rate
- place_rate
- avg_finish_position
- avg_time_index_score
- from_date
- to_date
- feature_version
- computed_at

#### damsire_condition_stats

母父ごとの条件傾向を保持する。

主な内容：

- damsire_name
- condition_key
- surface
- distance_band
- track_condition
- course_name
- sample_count
- win_rate
- place_rate
- avg_finish_position
- avg_time_index_score
- from_date
- to_date
- feature_version
- computed_at

#### course_bias_stats

コース・条件ごとの傾向を保持する。

主な内容：

- course_name
- surface
- distance
- track_condition
- frame_no
- running_style_category
- sample_count
- win_rate
- place_rate
- avg_finish_position
- from_date
- to_date
- feature_version
- computed_at

#### race_condition_stats

同条件レース全体の傾向を保持する。

主な内容：

- condition_key
- course_name
- surface
- distance
- track_condition
- sample_count
- favorite_reliability_score
- upset_likelihood_score
- average_payout
- from_date
- to_date
- feature_version
- computed_at

### 10.3 Runner Feature 系

#### feature_runs

Feature 生成処理の実行単位を管理する。

主な内容：

- feature_run_id
- feature_version
- target_race_id
- generated_at
- source_data_range
- status

#### runner_feature_core

予想対象馬ごとの共通 Feature を保持する。

主な内容：

- race_id
- horse_id
- n_past_races
- recent_form_score
- days_since_last
- layoff_score
- weight_adjustment
- running_style_category
- feature_version
- feature_run_id

#### runner_feature_time_index

予想対象馬ごとのタイム指数系 Feature を保持する。

主な内容：

- race_id
- horse_id
- time_index_recent_runs
- time_index_baseline_samples
- time_index_final3f_runs
- recent_time_index_score
- feature_version
- feature_run_id

#### runner_feature_condition

予想対象馬ごとの条件適性 Feature を保持する。

主な内容：

- race_id
- horse_id
- distance_fit_score
- course_fit_score
- going_fit_score
- same_condition_runs
- similar_condition_runs
- feature_version
- feature_run_id

※ 条件実績集計は時点依存が強いため、常設保存するかどうかは慎重に判断する。

#### runner_feature_pedigree

予想対象馬ごとの血統 Feature を保持する。

主な内容：

- race_id
- horse_id
- sire_condition_score
- sire_distance_band_score
- sire_surface_score
- sire_going_score
- damsire_condition_score
- damsire_distance_band_score
- damsire_surface_score
- pedigree_ancestor_count
- feature_version
- feature_run_id

#### runner_feature_workout

予想対象馬ごとの調教 Feature を保持する。

主な内容：

- race_id
- horse_id
- workout_recent_count
- workout_days_since
- workout_best_last1f
- workout_has_recent
- feature_version
- feature_run_id

#### runner_feature_pace

予想対象馬ごとのペース・展開 Feature を保持する。

主な内容：

- race_id
- horse_id
- recent_last3f_score
- recent_pace_delta
- running_style_category
- front_pressure
- style_advantage_score
- expected_position_group
- feature_version
- feature_run_id

#### runner_feature_race_trend

予想対象馬ごとのレース傾向 Feature を保持する。

主な内容：

- race_id
- horse_id
- frame_bias_score
- running_style_bias_score
- favorite_reliability_score
- upset_likelihood_score
- same_condition_race_count
- feature_version
- feature_run_id

---

## 11. Feature と予想エージェントの関係

Feature Data は、各予想エージェントの入力として利用する。

| Feature グループ | 主な利用エージェント |
| --- | --- |
| 共通 Feature | 統括さん、各予想エージェント |
| タイム指数 Feature | 指数予想屋さん |
| 条件適性 Feature | 得意条件予想屋さん |
| 血統 Feature | 血統ロマン派さん |
| レース傾向 Feature | レース傾向予想屋さん |
| ペース・展開 Feature | 展開予想屋さん |
| 調教 Feature | 統括さん、必要に応じた専門エージェント |

予想エージェントは Feature Data を参照し、それぞれの専門ロジックで評価を行う。

Feature Data 自体は、予想エージェントの最終判断ではない。

---

## 12. 非機能要件

Feature Data は以下を満たすことを目標とする。

- Core Database から再生成できる
- Feature Version を管理できる
- 予想時点の情報だけで生成できる
- Aggregate Feature には集計対象期間を持たせる
- 生成日時を追跡できる
- 対象レース・対象馬と紐づけられる
- 予想結果と紐づけて検証できる
- 欠損値を明示的に扱える
- Feature 追加・変更に対応できる
- 計算コストが高い Feature はキャッシュできる
- 誤って未来情報を使わない構成にする

---

## 13. 本フェーズで扱わない内容

本ドキュメントでは以下は対象外とする。

- Raw Data の保存方式
- Core Database の詳細設計
- 予想エージェントの評価ロジック
- Agent スコア
- 予想印
- 買い目
- 記事本文生成
- WordPress連携
- UI設計
- インフラ設計

これらは後続フェーズで定義する。

---

## Appendix

現在の特徴量計算や既存の Feature 関連テーブルについては、以下の資料を参照する。

- database-data-inventory.md
- feature-calculation-current.md
