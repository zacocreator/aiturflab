# Feature Database Schema Design

## 1. 目的

本ドキュメントでは、本システムにおける Feature Data の物理設計案を定義する。

Feature Data は、Core Database に保持された競馬の基本事実をもとに、予想・分析・検証で利用するために生成される派生データである。

本ドキュメントは、実装前の v0.1 設計案として作成する。実際に取得可能なデータ、既存の特徴量計算ロジック、処理速度、検証方針に応じて、後続フェーズで調整する。

---

## 2. 設計方針

Feature Database では、以下を基本方針とする。

- Core Database の事実情報から生成される派生データを保存する
- Core Database には Feature を混ぜない
- Prediction Data には Feature を混ぜない
- Feature は予想エージェントの判断材料として扱う
- Feature は可能な限り再計算可能にする
- 予想時点より未来の情報を使わない
- Feature Version を管理する
- Feature Run を管理する
- 集計系 Feature には集計対象期間を持たせる
- レース単位・馬単位で再実行できる構成にする

---

## 3. Feature Data の3分類

本システムでは、Feature Data を以下の3種類に分けて管理する。

```text
1. Result Feature
   過去の1走ごとの結果を評価した Feature

2. Aggregate Feature
   複数レース・複数出走結果を集計して作る傾向辞書 Feature

3. Runner Feature
   予想対象レースに出走する各馬へ当てはめた Feature
```

基本的な流れは以下とする。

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

---

## 4. 想定テーブル一覧

| 分類 | テーブル名 | 内容 |
| --- | --- | --- |
| Run管理 | feature_runs | Feature生成処理の実行単位 |
| Result Feature | time_index_baselines | 条件別基準時計 |
| Result Feature | result_time_index_scores | 各走のタイム指数 |
| Aggregate Feature | sire_condition_stats | 種牡馬ごとの条件傾向 |
| Aggregate Feature | damsire_condition_stats | 母父ごとの条件傾向 |
| Aggregate Feature | course_bias_stats | コース・枠・脚質傾向 |
| Aggregate Feature | race_condition_stats | 同条件レース傾向 |
| Aggregate Feature | jockey_condition_stats | 騎手ごとの条件傾向 |
| Aggregate Feature | trainer_condition_stats | 調教師ごとの条件傾向 |
| Runner Feature | runner_feature_core | 予想対象馬ごとの共通Feature |
| Runner Feature | runner_feature_time_index | 予想対象馬ごとの指数Feature |
| Runner Feature | runner_feature_condition | 予想対象馬ごとの条件適性Feature |
| Runner Feature | runner_feature_pedigree | 予想対象馬ごとの血統Feature |
| Runner Feature | runner_feature_pace | 予想対象馬ごとの展開Feature |
| Runner Feature | runner_feature_workout | 予想対象馬ごとの調教Feature |
| Runner Feature | runner_feature_race_trend | 予想対象馬ごとのレース傾向Feature |

---

## 5. 共通方針

### 5.1 feature_version

Feature の計算ロジックは将来的に変更される可能性があるため、Feature 系テーブルには原則として `feature_version` を持たせる。

例：

```text
feature_v0.1.0
```

### 5.2 feature_run_id

Feature 生成処理の実行単位を追跡するため、Runner Feature 系テーブルには原則として `feature_run_id` を持たせる。

これにより、以下を追跡する。

- いつ生成されたか
- どのレース向けに生成されたか
- どの Feature Version で生成されたか
- どの処理が成功・失敗したか

### 5.3 from_date / to_date

Aggregate Feature には、集計対象期間を示す `from_date` / `to_date` を持たせる。

特に `to_date` は重要である。予想対象レースより未来の情報を含む Aggregate Feature を使わないようにするため、Runner Feature 生成時に `to_date < race_date` を確認する。

### 5.4 欠損値

Feature が生成できない場合は、欠損を明示的に扱う。

方針：

- 値が不明な場合は NULL を許容する
- サンプル不足は sample_count で判断できるようにする
- 信頼度を表す confidence を持たせる
- 0 と NULL を混同しない

---

## 6. テーブル定義

## 6.1 feature_runs

Feature 生成処理の実行単位を管理する。

### 主な用途

- Feature 生成履歴の追跡
- 再実行管理
- Prediction Data との紐づけ
- エラー調査

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| feature_run_id | TEXT | yes | Feature生成実行ID |
| feature_version | TEXT | yes | Feature Version |
| target_race_id | TEXT | no | 対象レースID |
| target_date | DATE | no | 対象日付 |
| run_type | TEXT | yes | result / aggregate / runner |
| status | TEXT | yes | pending / running / succeeded / failed |
| source_data_from | DATE | no | 参照データ開始日 |
| source_data_to | DATE | no | 参照データ終了日 |
| started_at | DATETIME | no | 開始日時 |
| finished_at | DATETIME | no | 終了日時 |
| error_message | TEXT | no | エラー内容 |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (feature_run_id)
```

### インデックス案

```text
INDEX (feature_version)
INDEX (target_race_id)
INDEX (target_date)
INDEX (run_type, status)
```

---

## 6.2 time_index_baselines

条件別の基準時計を保持する。Result Feature 生成時に、各走のタイム指数を算出するための基準として利用する。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| baseline_id | TEXT | yes | 基準時計ID |
| course_name | TEXT | yes | 競馬場名 |
| surface | TEXT | yes | 芝 / ダート |
| distance | INTEGER | yes | 距離 |
| track_condition | TEXT | no | 馬場状態 |
| race_class | TEXT | no | クラス |
| baseline_seconds | REAL | yes | 基準時計 |
| sample_count | INTEGER | yes | サンプル数 |
| from_date | DATE | no | 集計開始日 |
| to_date | DATE | no | 集計終了日 |
| confidence | REAL | no | 信頼度 |
| feature_version | TEXT | yes | Feature Version |
| computed_at | DATETIME | yes | 計算日時 |

### 主キー

```text
PRIMARY KEY (baseline_id)
```

### 一意キー案

```text
UNIQUE (course_name, surface, distance, track_condition, race_class, from_date, to_date, feature_version)
```

---

## 6.3 result_time_index_scores

各レース結果に対するタイム指数を保持する。これは過去1走を評価した Result Feature である。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| race_id | TEXT | yes | レースID |
| horse_id | TEXT | yes | 馬ID |
| baseline_id | TEXT | no | 使用した基準時計ID |
| finish_seconds | REAL | no | 走破タイム秒換算 |
| baseline_seconds | REAL | no | 基準時計 |
| base_time_score | REAL | no | 基礎タイムスコア |
| margin_score | REAL | no | 着差補正スコア |
| final_3f_score | REAL | no | 上がり評価スコア |
| race_level_score | REAL | no | レースレベル補正 |
| time_index_score | REAL | no | 最終タイム指数 |
| time_index_confidence | REAL | no | 信頼度 |
| feature_version | TEXT | yes | Feature Version |
| computed_at | DATETIME | yes | 計算日時 |

### 主キー

```text
PRIMARY KEY (race_id, horse_id, feature_version)
```

### 外部キー

```text
race_id -> races.race_id
horse_id -> horses.horse_id
baseline_id -> time_index_baselines.baseline_id
```

---

## 6.4 sire_condition_stats

種牡馬ごとの条件傾向を保持する。これは Aggregate Feature であり、runner_feature_pedigree 生成時に参照する。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| sire_id | TEXT | no | 種牡馬ID |
| sire_name | TEXT | yes | 種牡馬名 |
| condition_key | TEXT | yes | 条件キー |
| course_name | TEXT | no | 競馬場名 |
| surface | TEXT | no | 芝 / ダート |
| distance_band | TEXT | no | 距離帯 |
| track_condition | TEXT | no | 馬場状態 |
| sample_count | INTEGER | yes | サンプル数 |
| win_rate | REAL | no | 勝率 |
| place_rate | REAL | no | 複勝率 |
| avg_finish_position | REAL | no | 平均着順 |
| avg_time_index_score | REAL | no | 平均タイム指数 |
| roi_win | REAL | no | 単勝回収率 |
| roi_place | REAL | no | 複勝回収率 |
| confidence | REAL | no | 信頼度 |
| from_date | DATE | no | 集計開始日 |
| to_date | DATE | yes | 集計終了日 |
| feature_version | TEXT | yes | Feature Version |
| computed_at | DATETIME | yes | 計算日時 |

### 主キー

```text
PRIMARY KEY (sire_name, condition_key, to_date, feature_version)
```

### インデックス案

```text
INDEX (sire_id)
INDEX (sire_name)
INDEX (condition_key)
INDEX (surface, distance_band)
INDEX (to_date)
INDEX (feature_version)
```

---

## 6.5 damsire_condition_stats

母父ごとの条件傾向を保持する。基本構造は sire_condition_stats と同様とする。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| damsire_id | TEXT | no | 母父ID |
| damsire_name | TEXT | yes | 母父名 |
| condition_key | TEXT | yes | 条件キー |
| course_name | TEXT | no | 競馬場名 |
| surface | TEXT | no | 芝 / ダート |
| distance_band | TEXT | no | 距離帯 |
| track_condition | TEXT | no | 馬場状態 |
| sample_count | INTEGER | yes | サンプル数 |
| win_rate | REAL | no | 勝率 |
| place_rate | REAL | no | 複勝率 |
| avg_finish_position | REAL | no | 平均着順 |
| avg_time_index_score | REAL | no | 平均タイム指数 |
| roi_win | REAL | no | 単勝回収率 |
| roi_place | REAL | no | 複勝回収率 |
| confidence | REAL | no | 信頼度 |
| from_date | DATE | no | 集計開始日 |
| to_date | DATE | yes | 集計終了日 |
| feature_version | TEXT | yes | Feature Version |
| computed_at | DATETIME | yes | 計算日時 |

### 主キー

```text
PRIMARY KEY (damsire_name, condition_key, to_date, feature_version)
```

---

## 6.6 course_bias_stats

コース・条件ごとの枠順や脚質傾向を保持する。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| condition_key | TEXT | yes | 条件キー |
| course_name | TEXT | yes | 競馬場名 |
| surface | TEXT | yes | 芝 / ダート |
| distance | INTEGER | no | 距離 |
| distance_band | TEXT | no | 距離帯 |
| track_condition | TEXT | no | 馬場状態 |
| frame_no | INTEGER | no | 枠番 |
| running_style_category | TEXT | no | 逃げ / 先行 / 差し / 追込 |
| sample_count | INTEGER | yes | サンプル数 |
| win_rate | REAL | no | 勝率 |
| place_rate | REAL | no | 複勝率 |
| avg_finish_position | REAL | no | 平均着順 |
| confidence | REAL | no | 信頼度 |
| from_date | DATE | no | 集計開始日 |
| to_date | DATE | yes | 集計終了日 |
| feature_version | TEXT | yes | Feature Version |
| computed_at | DATETIME | yes | 計算日時 |

### 主キー

```text
PRIMARY KEY (condition_key, frame_no, running_style_category, to_date, feature_version)
```

---

## 6.7 race_condition_stats

同条件レース全体の傾向を保持する。荒れやすさ、人気信頼度、平均配当などを扱う。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| condition_key | TEXT | yes | 条件キー |
| course_name | TEXT | yes | 競馬場名 |
| surface | TEXT | yes | 芝 / ダート |
| distance | INTEGER | no | 距離 |
| distance_band | TEXT | no | 距離帯 |
| track_condition | TEXT | no | 馬場状態 |
| race_class | TEXT | no | クラス |
| sample_count | INTEGER | yes | サンプル数 |
| favorite_win_rate | REAL | no | 1番人気勝率 |
| favorite_place_rate | REAL | no | 1番人気複勝率 |
| upset_likelihood_score | REAL | no | 荒れやすさ |
| avg_win_payout | REAL | no | 平均単勝払戻 |
| avg_place_payout | REAL | no | 平均複勝払戻 |
| avg_trifecta_payout | REAL | no | 平均三連単払戻 |
| confidence | REAL | no | 信頼度 |
| from_date | DATE | no | 集計開始日 |
| to_date | DATE | yes | 集計終了日 |
| feature_version | TEXT | yes | Feature Version |
| computed_at | DATETIME | yes | 計算日時 |

### 主キー

```text
PRIMARY KEY (condition_key, to_date, feature_version)
```

---

## 6.8 jockey_condition_stats

騎手ごとの条件傾向を保持する。初期実装では必須ではないが、将来的な拡張候補として定義する。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| jockey_id | TEXT | no | 騎手ID |
| jockey_name | TEXT | yes | 騎手名 |
| condition_key | TEXT | yes | 条件キー |
| course_name | TEXT | no | 競馬場名 |
| surface | TEXT | no | 芝 / ダート |
| distance_band | TEXT | no | 距離帯 |
| sample_count | INTEGER | yes | サンプル数 |
| win_rate | REAL | no | 勝率 |
| place_rate | REAL | no | 複勝率 |
| avg_finish_position | REAL | no | 平均着順 |
| confidence | REAL | no | 信頼度 |
| from_date | DATE | no | 集計開始日 |
| to_date | DATE | yes | 集計終了日 |
| feature_version | TEXT | yes | Feature Version |
| computed_at | DATETIME | yes | 計算日時 |

### 主キー

```text
PRIMARY KEY (jockey_name, condition_key, to_date, feature_version)
```

---

## 6.9 trainer_condition_stats

調教師ごとの条件傾向を保持する。初期実装では必須ではないが、将来的な拡張候補として定義する。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| trainer_id | TEXT | no | 調教師ID |
| trainer_name | TEXT | yes | 調教師名 |
| condition_key | TEXT | yes | 条件キー |
| course_name | TEXT | no | 競馬場名 |
| surface | TEXT | no | 芝 / ダート |
| distance_band | TEXT | no | 距離帯 |
| sample_count | INTEGER | yes | サンプル数 |
| win_rate | REAL | no | 勝率 |
| place_rate | REAL | no | 複勝率 |
| avg_finish_position | REAL | no | 平均着順 |
| layoff_win_rate | REAL | no | 休み明け勝率 |
| layoff_place_rate | REAL | no | 休み明け複勝率 |
| confidence | REAL | no | 信頼度 |
| from_date | DATE | no | 集計開始日 |
| to_date | DATE | yes | 集計終了日 |
| feature_version | TEXT | yes | Feature Version |
| computed_at | DATETIME | yes | 計算日時 |

### 主キー

```text
PRIMARY KEY (trainer_name, condition_key, to_date, feature_version)
```

---

## 6.10 runner_feature_core

予想対象馬ごとの共通 Feature を保持する。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| race_id | TEXT | yes | 対象レースID |
| horse_id | TEXT | yes | 馬ID |
| n_past_races | INTEGER | no | 過去走数 |
| days_since_last | INTEGER | no | 前走からの日数 |
| layoff_score | REAL | no | 休み明け補正 |
| recent_form_score | REAL | no | 近走評価 |
| weight_adjustment | REAL | no | 斤量補正 |
| body_weight_change_score | REAL | no | 馬体重増減評価 |
| running_style_category | TEXT | no | 逃げ / 先行 / 差し / 追込 |
| data_completeness | REAL | no | データ充足度 |
| confidence | REAL | no | 信頼度 |
| feature_run_id | TEXT | yes | Feature Run ID |
| feature_version | TEXT | yes | Feature Version |
| computed_at | DATETIME | yes | 計算日時 |

### 主キー

```text
PRIMARY KEY (race_id, horse_id, feature_version)
```

---

## 6.11 runner_feature_time_index

予想対象馬ごとのタイム指数系 Feature を保持する。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| race_id | TEXT | yes | 対象レースID |
| horse_id | TEXT | yes | 馬ID |
| time_index_recent_mean | REAL | no | 近走平均タイム指数 |
| time_index_recent_max | REAL | no | 近走最高タイム指数 |
| time_index_recent_last | REAL | no | 前走タイム指数 |
| time_index_trend | REAL | no | 指数推移 |
| time_index_std | REAL | no | 指数の安定度 |
| time_index_recent_runs | INTEGER | no | 参照走数 |
| time_index_baseline_samples | INTEGER | no | 基準時計サンプル数 |
| final3f_recent_mean | REAL | no | 近走上がり評価平均 |
| confidence | REAL | no | 信頼度 |
| feature_run_id | TEXT | yes | Feature Run ID |
| feature_version | TEXT | yes | Feature Version |
| computed_at | DATETIME | yes | 計算日時 |

### 主キー

```text
PRIMARY KEY (race_id, horse_id, feature_version)
```

---

## 6.12 runner_feature_condition

予想対象馬ごとの条件適性 Feature を保持する。時点依存が強いため、常設保存する場合は feature_run_id / feature_version / computed_at を必ず持たせる。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| race_id | TEXT | yes | 対象レースID |
| horse_id | TEXT | yes | 馬ID |
| distance_fit_score | REAL | no | 距離適性 |
| course_fit_score | REAL | no | コース適性 |
| surface_fit_score | REAL | no | 芝・ダート適性 |
| going_fit_score | REAL | no | 馬場適性 |
| rotation_fit_score | REAL | no | ローテーション適性 |
| same_condition_runs | INTEGER | no | 同条件出走数 |
| similar_condition_runs | INTEGER | no | 類似条件出走数 |
| same_condition_place_rate | REAL | no | 同条件複勝率 |
| confidence | REAL | no | 信頼度 |
| feature_run_id | TEXT | yes | Feature Run ID |
| feature_version | TEXT | yes | Feature Version |
| computed_at | DATETIME | yes | 計算日時 |

### 主キー

```text
PRIMARY KEY (race_id, horse_id, feature_version)
```

---

## 6.13 runner_feature_pedigree

予想対象馬ごとの血統 Feature を保持する。Aggregate Feature の sire_condition_stats / damsire_condition_stats を参照して生成する。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| race_id | TEXT | yes | 対象レースID |
| horse_id | TEXT | yes | 馬ID |
| sire_condition_score | REAL | no | 父の今回条件適性 |
| sire_distance_band_score | REAL | no | 父の距離帯適性 |
| sire_surface_score | REAL | no | 父の芝・ダート適性 |
| sire_going_score | REAL | no | 父の馬場適性 |
| damsire_condition_score | REAL | no | 母父の今回条件適性 |
| damsire_distance_band_score | REAL | no | 母父の距離帯適性 |
| damsire_surface_score | REAL | no | 母父の芝・ダート適性 |
| pedigree_ancestor_count | INTEGER | no | 血統情報の取得量 |
| pedigree_sample_count | INTEGER | no | 参照サンプル数 |
| confidence | REAL | no | 信頼度 |
| feature_run_id | TEXT | yes | Feature Run ID |
| feature_version | TEXT | yes | Feature Version |
| computed_at | DATETIME | yes | 計算日時 |

### 主キー

```text
PRIMARY KEY (race_id, horse_id, feature_version)
```

---

## 6.14 runner_feature_pace

予想対象馬ごとのペース・展開 Feature を保持する。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| race_id | TEXT | yes | 対象レースID |
| horse_id | TEXT | yes | 馬ID |
| recent_last3f_score | REAL | no | 近走上がり評価 |
| recent_pace_delta | REAL | no | 近走ペース差分 |
| running_style_category | TEXT | no | 脚質 |
| expected_position_group | TEXT | no | 想定位置取り |
| front_pressure | REAL | no | 先行圧 |
| style_advantage_score | REAL | no | 脚質有利不利 |
| pace_bias_score | REAL | no | ペースバイアス |
| confidence | REAL | no | 信頼度 |
| feature_run_id | TEXT | yes | Feature Run ID |
| feature_version | TEXT | yes | Feature Version |
| computed_at | DATETIME | yes | 計算日時 |

### 主キー

```text
PRIMARY KEY (race_id, horse_id, feature_version)
```

---

## 6.15 runner_feature_workout

予想対象馬ごとの調教 Feature を保持する。初期段階では取得可能な調教データの粒度に応じて簡易化してよい。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| race_id | TEXT | yes | 対象レースID |
| horse_id | TEXT | yes | 馬ID |
| workout_recent_count | INTEGER | no | 直近調教本数 |
| workout_days_since | INTEGER | no | 最終追い切りからの日数 |
| workout_best_last1f | REAL | no | 直近最速1F |
| workout_best_total | REAL | no | 直近最速全体時計 |
| workout_has_recent | INTEGER | no | 直近調教有無 |
| workout_last1f_score | REAL | no | 終い評価 |
| workout_condition_score | REAL | no | 調教状態評価 |
| confidence | REAL | no | 信頼度 |
| feature_run_id | TEXT | yes | Feature Run ID |
| feature_version | TEXT | yes | Feature Version |
| computed_at | DATETIME | yes | 計算日時 |

### 主キー

```text
PRIMARY KEY (race_id, horse_id, feature_version)
```

---

## 6.16 runner_feature_race_trend

予想対象馬ごとのレース傾向 Feature を保持する。Aggregate Feature の race_condition_stats / course_bias_stats を参照して生成する。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| race_id | TEXT | yes | 対象レースID |
| horse_id | TEXT | yes | 馬ID |
| frame_bias_score | REAL | no | 枠順バイアス |
| running_style_bias_score | REAL | no | 脚質バイアス |
| favorite_reliability_score | REAL | no | 人気信頼度 |
| upset_likelihood_score | REAL | no | 荒れやすさ |
| same_condition_race_count | INTEGER | no | 同条件レース数 |
| trend_match_score | REAL | no | 傾向一致度 |
| confidence | REAL | no | 信頼度 |
| feature_run_id | TEXT | yes | Feature Run ID |
| feature_version | TEXT | yes | Feature Version |
| computed_at | DATETIME | yes | 計算日時 |

### 主キー

```text
PRIMARY KEY (race_id, horse_id, feature_version)
```

---

## 7. condition_key 方針

Aggregate Feature では、条件を識別するために `condition_key` を利用する。

condition_key は、以下のような情報から生成する。

```text
course_name + surface + distance_band + track_condition + race_class
```

例：

```text
tokyo_turf_1600_good_3win
nakayama_dirt_1800_sloppy_open
kyoto_turf_middle_any_g2
```

初期段階では、人間が読める文字列でよい。将来的には、条件マスタを別途定義してもよい。

---

## 8. Feature Version 方針

Feature Version は、計算ロジックの変更単位で更新する。

例：

```text
feature_v0.1.0
feature_v0.2.0
```

Feature Version を変更する例：

- タイム指数計算式を変更した
- 距離帯の定義を変更した
- サンプル抽出条件を変更した
- 欠損値処理を変更した
- 血統スコアの重みを変更した

Feature Version を変更しない例：

- 同じロジックで新しいレースを追加計算した
- 同じロジックで再実行した
- エラー修正後に同じ計算をやり直した

---

## 9. 未来情報を使わないためのルール

予想対象レースの Runner Feature を生成するときは、以下を守る。

- 対象レースより後の results を使わない
- 対象レースより後の payouts を使わない
- 対象レースより後に確定した race_laps を使わない
- Aggregate Feature は `to_date < race_date` のものを使う
- 同一馬の過去走集計は `past_race_date < target_race_date` に限定する
- odds を使う場合は captured_at が予想時点以前のものだけ使う

これは本システムの検証信頼性に関わるため、最重要ルールとする。

---

## 10. 保存対象の優先度

初期実装では、すべての Feature テーブルを同時に実装しなくてよい。

### 10.1 優先度 高

まず実装する。

- feature_runs
- time_index_baselines
- result_time_index_scores
- runner_feature_core
- runner_feature_time_index
- runner_feature_condition
- runner_feature_pedigree

### 10.2 優先度 中

次に実装する。

- sire_condition_stats
- damsire_condition_stats
- course_bias_stats
- race_condition_stats
- runner_feature_pace
- runner_feature_race_trend

### 10.3 優先度 低

取得データや運用方針に応じて実装する。

- jockey_condition_stats
- trainer_condition_stats
- runner_feature_workout

---

## 11. Core Database との依存関係

| Feature | 主な参照元 |
| --- | --- |
| time_index_baselines | races, results |
| result_time_index_scores | races, results |
| sire_condition_stats | horses, races, results, result_time_index_scores |
| damsire_condition_stats | horses, races, results, result_time_index_scores |
| course_bias_stats | races, race_entries, results |
| race_condition_stats | races, results, payouts |
| runner_feature_core | races, race_entries, results, body_weights |
| runner_feature_time_index | result_time_index_scores |
| runner_feature_condition | races, results, race_entries |
| runner_feature_pedigree | horses, pedigree_ancestors, sire_condition_stats, damsire_condition_stats |
| runner_feature_pace | results, race_laps, race_pace_metrics |
| runner_feature_workout | workouts |
| runner_feature_race_trend | course_bias_stats, race_condition_stats |

---

## 12. Prediction Data との境界

Feature Data は、予想エージェントの判断材料である。

以下は Feature Data には保存しない。

- Agent のスコア
- Agent の順位
- 予想印
- 本命馬
- 穴馬フラグ
- 消し馬フラグ
- 買い目
- 予想コメント
- 記事本文

これらは Prediction Data または Article Data に保存する。

---

## 13. 未確定事項

本ドキュメントは v0.1 の想定設計であり、以下は今後確認・調整する。

- 実際に取得できる調教データの粒度
- race_pace_metrics の Core / Feature 境界
- タイム指数の具体的な計算式
- condition_key の正式な定義
- 距離帯の正式な区分
- sample_count が少ない場合の confidence 計算
- Feature テーブルを横持ちにするか縦持ちにするか
- SQLite 前提でよいか、将来的に PostgreSQL へ移行するか
- Feature Run の保持期間
- 再計算時に旧 Feature を残すか上書きするか
- Aggregate Feature の更新頻度

---

## 14. 次に作成するドキュメント

本ドキュメントの次に、以下を作成する。

- prediction_schema.md
- time_index_rules.md
- condition_feature_rules.md
- pedigree_feature_rules.md
- pace_feature_rules.md
