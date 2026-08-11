# Prediction Agent v0 Design

## 1. 目的

Prediction Agent v0 は、機械学習ではなくルールベースで予想スコアを作る初期実装である。
主目的は以下の 2 点。

- `runner_feature_time_index` を使って、レース前に利用可能な情報だけで馬ごとの強さを順位付けする
- 強さと市場評価のズレを `value_score` として定義し、妙味馬と危険人気馬を抽出する

この段階では、予想ロジックの枠組みと入出力を固める。
本ドキュメントでは実装方針のみを定め、本実装はまだ行わない。

---

## 2. v0 の位置づけ

v0 は Prediction Agent の最初の土台であり、以下の性質を持つ。

- 入力は主に `runner_feature_time_index` と `results` 由来の市場情報に限定する
- 学習済みモデルは使わない
- 生の Time Index をそのまま使わず、直近平均・直近スコア・信頼度で整える
- 人気やオッズと比較して「買われすぎ / 買われていない」を見る
- 出力は既存の Prediction Data 設計に沿って `agent_scores` / `agent_predictions` へ載せられる形にする

v0 は単一 Agent で開始する。
役割上は `index_agent` に近いが、単純な指数順位ではなく `strength_score` と `value_score` を併用する。

---

## 3. 入力データ

## 3.1 主入力

`runner_feature_time_index`

使用する列:

- `race_id`
- `horse_id`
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
- `feature_version`

## 3.2 市場入力

`results` または予想時点で参照可能なオッズ系テーブルから、少なくとも以下を使う。
MVP では既存DB上で扱いやすい列を優先する。

- `popularity`
- `win_odds`

注意:

- 本番のレース前運用では `results` の確定着順は使わない
- `popularity` / `win_odds` は予想時点で取得可能なソースへ後で置き換える
- v0 設計時点では、市場評価とのズレを見るための入力として整理しておく

## 3.3 利用条件

v0 の標準対象は以下とする。

- `recent_n_runs >= 3`
- `feature_confidence >= 0.6`

対象外の馬は完全除外ではなく、低信頼としてスコアを下げる。

---

## 4. strength_score 方針

## 4.1 役割

`strength_score` は、馬そのものの走力期待を表すスコアである。
市場人気は使わず、過去走由来の Time Index 系特徴量を中心に構成する。

## 4.2 主軸と補助

主軸:

- `recent_5_mean`

補助:

- `recent_3_mean`
- `last_time_index_score`
- `time_index_trend`
- `same_course_mean`
- `same_distance_mean`
- `same_surface_mean`

信頼補正:

- `feature_confidence`
- `recent_n_runs`
- `days_since_last_race`

## 4.3 初期計算イメージ

まず各特徴量を race 内または全体基準で比較可能な形に正規化し、その後に加重合成する。

初期の考え方:

```text
base_strength
  = w1 * recent_5_mean
  + w2 * recent_3_mean
  + w3 * last_time_index_score
  + w4 * time_index_trend
  + w5 * same_course_mean
  + w6 * same_distance_mean
  + w7 * same_surface_mean
```

その後、信頼補正を掛ける。

```text
strength_score = base_strength * confidence_multiplier * freshness_multiplier
```

## 4.4 初期重みの考え方

Validation 結果から、優先順位は次の通りに置く。

1. `recent_5_mean`
2. `recent_3_mean`
3. `last_time_index_score`
4. `time_index_trend`
5. 条件一致平均系

初期案:

- `recent_5_mean`: 最重要
- `recent_3_mean`: `recent_5_mean` より少し弱い補助
- `last_time_index_score`: 一発の反映として補助
- `time_index_trend`: 上昇下降の微調整
- `same_course_mean` / `same_distance_mean` / `same_surface_mean`: 条件適性の補正

## 4.5 低信頼の扱い

- `recent_n_runs < 3`: 強さ評価の信頼不足として減点
- `feature_confidence < 0.6`: 原則低信頼
- `days_since_last_race > 365`: 長期休養として減点
- `days_since_last_race` が極端に短いケース: 過密ローテとして後で別途見直し対象

## 4.6 長期休養ルール

初期案:

- `days_since_last_race > 365`: 明確に減点
- `days_since_last_race > 180`: 軽い減点候補

v0 ではまず `> 365` を明示ルールとし、180 日基準は実装時の確認項目とする。

---

## 5. value_score 方針

## 5.1 役割

`value_score` は、強さに対して市場評価が過小かどうかを見るスコアである。
狙いは「強いのに人気がない馬」を拾うことにある。

## 5.2 基本思想

- `strength_rank` が高い
- `popularity_rank` が低い

この差が大きい馬を妙味ありとみなす。

反対に、

- `popularity_rank` が高い
- `strength_rank` が低い

この差が大きい馬は危険人気馬候補とみなす。

## 5.3 初期計算イメージ

```text
rank_gap = popularity_rank - strength_rank
```

解釈:

- `rank_gap > 0`: 市場より強い評価
- `rank_gap < 0`: 市場より弱い評価

この差に対して、`win_odds` による補正を掛ける。

## 5.4 オッズ補正

極端な人気馬は、強くても妙味が出にくい。
そのため、`win_odds` が低すぎる馬は `value_score` を抑える。

初期方針:

- 低オッズ馬: `value_score` を下げる
- 中穴帯: `value_score` を維持しやすい
- 大穴帯: `rank_gap` だけで過大評価しないよう、`strength_score` 下限も見る

要するに、v0 の `value_score` は以下を同時に満たす馬を高くする。

- `strength_rank` が高い
- `popularity_rank` が低い
- `win_odds` が過剰に低くない
- `strength_score` 自体が一定以上ある

---

## 6. strength_rank と popularity_rank

v0 では各 race 内で以下の順位を作る。

- `strength_rank`: `strength_score` 降順
- `value_rank`: `value_score` 降順
- `popularity_rank`: `popularity` 昇順

補足:

- `popularity` 欠損時は `win_odds` から代替順位を作る
- `popularity` と `win_odds` が両方欠損なら `value_score` の信頼を下げる

---

## 7. 初期印ルール

v0 の印は `strength_score` と `value_score` の両方を使って決める。

## 7.1 基本ルール

- `◎`: `strength_rank = 1` かつ `feature_confidence` 十分
- `○`: `strength_rank` 上位
- `▲`: `value_rank` 上位で妙味が高い
- `△`: `strength` または `value` で拾う補完候補
- `☆`: 人気薄で `value_score` が高い馬
- `危険`: 人気上位だが `strength_rank` が低い馬

## 7.2 v0 の具体案

初期案:

- `◎`: `strength_rank = 1` かつ `feature_confidence >= 0.8`
- `○`: `strength_rank = 2`
- `▲`: `value_rank = 1`
- `△`: `strength_rank 3-5` または `value_rank 2-3`
- `☆`: `popularity_rank >= 6` かつ `value_rank <= 3`
- `危険`: `popularity_rank <= 3` かつ `strength_rank >= 6`

同一馬に複数条件が当たる場合は、優先順位を持たせる。

初期優先順位:

1. `危険`
2. `◎`
3. `○`
4. `▲`
5. `☆`
6. `△`

実装時には、`危険` を通常印と別フラグで持つ案も有力である。

---

## 8. Prediction Data への出力方針

v0 は新しい物理テーブルを増やさず、既存の Prediction Data 設計へ載せる。

## 8.1 agent_scores

`agent_scores` へ保存する想定項目:

- `prediction_run_id`
- `race_id`
- `horse_id`
- `agent_id`
- `raw_score`: `strength_score`
- `normalized_score`: race 内正規化後の `strength_score`
- `rank`: `strength_rank`
- `confidence`: 予想信頼度
- `score_version`: `prediction_v0.1.0`
- `feature_version`

`value_score` は次のいずれかで扱う。

- `agent_scores` の別 `agent_id` として保存する
- `agent_predictions` の理由文・補助項目へ載せる
- 将来 `supervisor` 集約時に評価する

v0 では実装単純性を優先し、まずは以下の 2 スコアを内部計算対象として整理する。

- `strength_score`
- `value_score`

## 8.2 agent_predictions

`agent_predictions` へ保存する想定項目:

- `mark`
- `predicted_rank`
- `evaluation_summary`
- `positive_reasons`
- `negative_reasons`
- `recommended_flag`
- `hidden_pick_flag`
- `eliminate_flag`
- `confidence`
- `prediction_version`
- `feature_version`

出力例:

- `◎`: 本命
- `▲`: 妙味あり
- `☆`: 人気薄注意
- `危険`: 危険人気

`危険` は `mark` に直接入れるか、`eliminate_flag = 1` として持つかを実装時に決める。
v0 設計では後者を優先候補とする。

---

## 9. v0 の入力特徴量整理

Prediction Agent v0 の一次入力候補を整理すると以下になる。

必須:

- `recent_5_mean`
- `recent_3_mean`
- `last_time_index_score`
- `time_index_trend`
- `recent_n_runs`
- `days_since_last_race`
- `feature_confidence`
- `popularity`
- `win_odds`

二次候補:

- `same_course_mean`
- `same_distance_mean`
- `same_surface_mean`
- `recent_5_max`
- `recent_5_min`

v0 では必須項目から始め、条件一致平均系は補助入力とする。

---

## 10. 実装時の最小手順

実装時は以下の順で進める。

1. race ごとに `runner_feature_time_index` を読み込む
2. 市場情報として `popularity` / `win_odds` を結合する
3. `strength_score` を計算する
4. race 内で `strength_rank` を作る
5. `strength_rank` と市場順位から `value_score` を計算する
6. `value_rank` を作る
7. 印ルールを適用する
8. `agent_scores` / `agent_predictions` に保存する

---

## 11. v0 の確認ポイント

実装後に最低限確認すること:

- `strength_rank = 1` の勝率 / 複勝率
- `value_rank = 1` の勝率 / 複勝率
- `◎` の勝率 / 複勝率 / ROI
- `☆` の回収率
- `危険` の凡走率
- `strength_rank` と人気順位の相関
- `value_score` と回収率の関係

---

## 12. この段階でまだやらないこと

- 機械学習による重み最適化
- 複数 Agent の本格統合
- pace / pedigree / condition の本統合
- 記事生成との連携実装
- Validation 本実装
- 自動実行

v0 は、Time Index 系特徴量を使ったルールベース予想の最小成立を優先する。
