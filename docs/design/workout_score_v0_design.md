# Workout Score v0 Design

## 1. Goal

`workout_score_v0` は、`runner_feature_workout` をもとに出走馬ごとの調教補助評価を作るための設計である。

ここでの目的は、調教時計の単純な優劣比較ではなく、以下を保存・観察できる状態を作ることにある。

- 直近でどの程度順調に追えているか
- 調教データがどの程度揃っているか
- 調教面でプラス材料があるか、評価不能か
- 既存の `Prediction Agent v0` と並べて比較できるか

この段階では、`workout_score_v0` を `strength_score` に混ぜない。
まずは独立した補助 Agent として保存し、summary / validation で挙動を観察する。

---

## 2. Responsibility

`workout_score_v0` の責務は以下に限定する。

- `runner_feature_workout` を予想直前に使いやすい形へ圧縮する
- 出走馬ごとに調教面の補助スコアを付与する
- race 内順位と confidence を保存する
- 後続の `workout_agent_v0` や統括 Prediction に接続しやすい形にする

責務に含めないものは以下。

- 最終予想印の決定
- `strength_score` の直接上書き
- course / distance をまたいだ調教時計の強い優劣判定
- ROI 最適化
- 記事専用文面の生成

層の分離は以下で固定する。

- Feature 層: `runner_feature_workout`
- Prediction 層: `workout_score_v0`
- Article 層: `workout_score_v0` を必要に応じて参照
- Validation 層: 保存済み score を集計

---

## 3. Storage Choice

保存先は新規の `workout_agent_scores` ではなく、既存の `agent_scores` を再利用する方針とする。

理由:

- 既存設計は複数 Agent の比較保存を `prediction_agents` + `agent_scores` に寄せている
- `workout_score_v0` は horse 単位の独立スコアであり、`agent_scores` の責務に一致する
- 将来 `index_agent_v0` と `workout_agent_v0` を同一 race / 同一 run で比較しやすい
- Validation / Article / 運用 CLI が既存の run / agent 単位構造に乗せやすい

したがって以下を採用する。

- `prediction_agents.agent_id = workout_agent_v0`
- `agent_scores.raw_score = workout_score`
- `agent_scores.normalized_score = race 内正規化後の workout_score`
- `agent_scores.rank = workout_rank`
- `agent_scores.confidence = workout_score_confidence`

この段階では `agent_predictions` への保存は必須にしない。
まずは score 保存と summary / validation 観察を優先する。

必要になれば後続で以下を追加できる。

- `agent_predictions` に調教コメント要約を保存
- 統括 Prediction 側で `workout_agent_v0` を参照

---

## 4. Input Features To Use

Phase 2 時点で主に使う特徴量は以下。

- `workout_count_14d`
- `workout_count_30d`
- `days_since_latest_workout`
- `workout_freshness_score`
- `workout_intensity_score`
- `workout_feature_confidence`

補助的に使えるもの:

- `latest_workout_date`
- `latest_course_type`
- `latest_distance`
- `latest_time`
- `latest_last_3f`
- `latest_last_1f`
- `best_time_30d`
- `avg_time_30d`

ただし補助項目は、コメント生成や軽い補正に留める。

---

## 5. Input Features Not To Use Aggressively

以下は v0 では主スコアの中核にしない。

- `latest_time` の単純な速さ比較
- `best_time_30d` の全馬横断比較
- `avg_time_30d` の全馬横断比較
- `latest_last_3f` の全馬横断比較
- `latest_last_1f` の全馬横断比較

理由:

- `HANRO` と `WOOD` で時計の意味が異なる
- 4F / 5F / 6F / 9F をまたぐと比較軸が崩れる
- Phase 2 では raw データの coverage 差も大きい
- 調教時計の速さをそのまま強い予想材料にすると誤用しやすい

そのため v0 では、調教量・鮮度・データ充足度を優先する。

---

## 6. Handling Confidence 0.0

`workout_feature_confidence = 0.0` は「低評価」ではなく「評価不能 / unknown」として扱う。

方針:

- `raw_score` は強い減点にしない
- `normalized_score` は race 内比較に入れるが、unknown 群を最下位固定にはしない
- `confidence` は `0.0` のまま保存する
- summary / validation では unknown 群を別集計する

期待する挙動:

- 調教データがない馬を雑に消し込まない
- coverage 差が大きい期間でも score 解釈を誤りにくい
- 将来の backfill 拡張後に比較しやすい

---

## 7. HANRO / WOOD / Distance Handling

### 7.1 Course Type

`latest_course_type` は以下を前提に扱う。

- `HANRO`
- `WOOD`
- `UNKNOWN`

v0 では course_type ごとの別スコア体系までは作らない。
ただし時計比較を強く行わないため、course_type は主に以下に使う。

- コメント材料
- 将来の補正設計のための観察軸
- summary / validation の切り口

### 7.2 Distance

`latest_distance` は参考値として保持する。

v0 のルール:

- 同距離なら軽い補足に使ってよい
- 異距離をまたいだ時計比較は強く行わない
- `best_time_30d` / `avg_time_30d` も強い序列化には使わない

### 7.3 Time Fields

以下の time 系は「順調さの補助材料」として扱う。

- `latest_time`
- `latest_last_3f`
- `latest_last_1f`

使い方:

- 直近追い切りが存在するか
- 終い情報まで揃っているか
- コメント上の補助表現

使わないこと:

- course_type / distance を無視した全馬一律ランキング

---

## 8. Score Rule

## 8.1 Basic Idea

`workout_score_v0` は「速い時計スコア」ではなく、以下の合成とする。

- 直近で追えているか
- 本数が不足していないか
- データがある程度揃っているか
- 休み明けすぎないか

## 8.2 Raw Components

主な構成要素:

- `freshness_component`
- `count_component`
- `intensity_component`
- `completeness_component`

例:

```text
freshness_component
  = workout_freshness_score

count_component
  = f(workout_count_14d, workout_count_30d)

intensity_component
  = workout_intensity_score

completeness_component
  = workout_feature_confidence
```

## 8.3 Raw Score Image

v0 の raw score は 0-100 を目安にする。

概念式:

```text
workout_score_raw
  = 35 * freshness_component
  + 30 * count_component
  + 20 * intensity_component
  + 15 * completeness_component
```

注意:

- 係数は初回実装時に簡易調整してよい
- ただし completeness を過大評価しない
- 時計そのものの速さで一気に点差が開かないようにする

## 8.4 Unknown Handling

`workout_feature_confidence = 0.0` の場合:

- `workout_score_raw = NULL` または中立値近辺のいずれかで扱う案がある
- v0 では比較観察しやすさを優先し、`raw_score = NULL` を第一候補とする

理由:

- unknown と低評価を明確に分けられる
- validation で unknown 群を別管理しやすい

race 内順位が必要な場合は以下のどちらかを採る。

1. `NULL` を rank 対象外にする
2. 中立値 50 を仮置きし、confidence で区別する

v0 の推奨は 1。
つまり「評価可能な馬だけ rank を付け、unknown は rank なし」にする。

## 8.5 Normalized Score

`normalized_score` は、同一 race 内で比較可能な形にするために 0-100 に正規化する。

ただし unknown 群は以下とする。

- `normalized_score = NULL`
- `rank = NULL`
- `confidence = 0.0`

---

## 9. Agent Identity And Run Strategy

Agent 定義:

- `agent_id = workout_agent_v0`
- `agent_name = Workout Agent v0`
- `agent_type = workout`

run 戦略は 2 案ある。

1. `prediction_run_id` を既存 index 系 run と分ける
2. 将来の統括 run に揃えて同じ `prediction_run_id` へ保存する

v0 では 1 を推奨する。

理由:

- まだ最終予想ではない
- 独立観察しやすい
- index 系 Prediction と副作用なく比較できる

run 例:

```text
workout_score_v0_20210101_20260708_20260709180000
```

---

## 10. CLI Proposal

想定 CLI は以下。

### 10.1 Generate

```text
scripts/run_workout_score_v0.py
```

主な引数:

- `--db-path`
- `--start-date`
- `--end-date`
- `--race-id` 複数指定可
- `--feature-version`
- `--prediction-version`
- `--prediction-run-id` 任意指定
- `--save`
- `--preview`

役割:

- `runner_feature_workout` を読み込む
- `agent_scores` 用の `workout_agent_v0` score を生成する
- preview または保存する

### 10.2 Summary

```text
scripts/summarize_workout_score_v0.py
```

主な引数:

- `--db-path`
- `--prediction-run-id`
- `--start-date`
- `--end-date`
- `--json`

役割:

- 件数
- unknown 比率
- confidence 分布
- rank 1 の成績
- course_type 別傾向

### 10.3 Compare

```text
scripts/compare_index_and_workout_scores.py
```

後続候補:

- `index_agent_v0` と `workout_agent_v0` の順位差比較
- 同一 race 内での補助的なズレ観察

これは v0 初回実装では必須ではない。

---

## 11. Validation / Summary Metrics

最初に見るべき指標は以下。

### 11.1 Coverage

- score 保存件数
- `confidence = 0.0` 件数
- rank 付与件数
- year 別 coverage

### 11.2 Score Distribution

- `raw_score` min / max / avg
- `normalized_score` min / max / avg
- confidence 分布
- `HANRO / WOOD / UNKNOWN` 別件数
- `latest_distance` 別件数

### 11.3 Predictive Observation

まだ最終予想ではないが、観察用に以下を見る。

- `workout_rank = 1` の勝率 / 複勝率
- `workout_rank <= 3` の勝率 / 複勝率
- confidence 帯別成績
- `days_since_latest_workout` 帯別成績
- `workout_count_14d` 帯別成績

### 11.4 Comparison With Existing Prediction

- `strength_rank` と `workout_rank` の差
- `◎` 馬の中で調教 unknown がどれくらいあるか
- `index_agent_v0` 上位馬に対する workout 補助の偏り

### 11.5 Article Support Observation

- 記事主要印馬のうち workout score あり件数
- workout unknown だが印が付いている馬の割合
- workout 補足文が出る race の割合

---

## 12. Validation Method

Validation は新テーブル追加ではなく、保存済み `agent_scores` と既存 Core / Prediction を結合して行う。

主な参照元:

- `prediction_runs`
- `prediction_agents`
- `agent_scores`
- `agent_predictions`
- `races`
- `entries`
- `results`
- `payouts`
- `runner_feature_workout`

ポイント:

- まずは「調教 score がどの程度埋まり、どう偏るか」を見る
- 予想スコアへの統合可否は後続判断にする
- ROI 最適化はまだ目的にしない

---

## 13. Out Of Scope

`workout_score_v0` では以下をやらない。

- `strength_score` への直接統合
- 調教時計の高度なコース別補正
- `HANRO` と `WOOD` の変換係数設計
- distance 正規化モデル
- `workout_agent_v0` の印付け保存
- 買い目生成
- 記事専用の強い煽り文句生成
- 自動週次実行

---

## 14. Recommended Implementation Order

1. `prediction_agents` に `workout_agent_v0` を追加
2. `run_workout_score_v0.py` preview 実装
3. 小範囲で `agent_scores` 保存
4. `summarize_workout_score_v0.py` 実装
5. `index_agent_v0` との比較 summary
6. Article / Validation で補助観察

---

## 15. Decision Summary

Phase 2 時点の判断は以下で固定する。

- 保存先は新規 `workout_agent_scores` ではなく `agent_scores`
- `agent_id = workout_agent_v0` として独立保存する
- `runner_feature_workout` は Feature 層のまま維持する
- `workout_score_v0` は補助評価であり、Prediction 主スコアには混ぜない
- `confidence = 0.0` は低評価ではなく unknown として扱う
- `HANRO / WOOD / distance` をまたいだ時計比較は強く行わない
- 最初は score 保存と summary / validation 観察を優先する

---

## 16. Current Interpretation (2026-07-09)

2021-01-01 〜 2026-07-08 の preview / save / summary まで確認した時点で、`workout_agent_v0` は以下のように解釈するのが妥当である。

- 調教Agent単体での主目的は「順調に追えているか」「材料が揃っているか」の補助評価である
- 速い時計そのものを強く評価する Agent ではない
- `confidence = 0.0` は低評価ではなく、データ不足または coverage 外による評価不能を意味する
- `raw_score` は調教量・鮮度・強度・データ充足度の合成であり、特に直近本数と鮮度に反応しやすい
- `normalized_score` は race 内比較用であり、Agent 横断比較には直接使わない

2021-01-01 〜 2026-07-08 の観察結果の要点:

- unknown_rate は全体で約 27.9%
- 2021 年は coverage が低く、unknown_rate は約 41.6%
- 2026 年は coverage が高く、unknown_rate は約 11.2%
- `confidence = 0.9` が全体の多数を占める
- `raw_score` は高得点側に寄りやすく、平均は約 84 点

このため、現時点では以下の読み方を採る。

- `workout_agent_v0` は「高得点馬が強い」よりも「調教情報が十分あり、順調に進めている馬を拾いやすい」Agent と見る
- unknown 群を低評価扱いしない方が、coverage 差の大きい期間で誤解が少ない
- 2021-2023 の低 coverage 期間では、score より coverage / confidence の方が解釈上重要である

---

## 17. Current Limitations And Refinement Ideas

現時点で見えている課題は以下。

### 17.1 confidence 0.9 が多い

- 2021-2026 全体で `0.9` が多数派
- 現ルールだと「7日内 2 本以上 + latest_time / latest_last_1f あり」で上限に達しやすい

調整案:

- `0.9` 条件を厳しくする
- `count_7d >= 2` に加え `count_14d >= 3` を要求する
- `latest_distance >= 6` や `latest_course_type != UNKNOWN` を補助条件にする
- 現 `0.9` の一部を `0.8` に落とし、confidence 帯の分散を広げる

### 17.2 raw_score が高得点に寄りやすい

- 全体平均が約 84 点
- 上位サンプルは `96.5` に張り付きやすい
- score 上限付近の差が小さく、序列の解像度が高くない

調整案:

- `freshness_component` と `count_component` の寄与を少し下げる
- `intensity_component` を 0-1 の線形ではなく段階評価のまま抑える
- `raw_score = 100 * (...)` の代わりに 70 点基準へ寄せる
- 例:
  - `30 * freshness + 25 * count + 20 * intensity + 15 * completeness + 10 * reserve`
  - もしくは最終的に `raw_score` を 10-95 に clamp

### 17.3 unknown 群は低評価ではないが、成績は別物

- unknown 群の勝率・複勝率は「低い」とは限らない
- 特に地方や coverage 外のレースでは、unknown が単にデータ未取得を表している

解釈方針:

- unknown を rank 対象外にする現行方針は維持でよい
- Prediction 主スコアへ混ぜる前に、unknown を別カテゴリとして扱うルールが必要

### 17.4 期間差・場差の影響が大きい

- 2021-2023 は coverage が低く、2025-2026 は高い
- 中央と地方が混ざると unknown_rate が上振れしやすい

次段階の確認候補:

- 中央のみ summary
- 地方含む summary
- `course_name` / 開催場カテゴリ別の coverage 比較

---

## 18. Practical Conclusion Before Integration

`workout_agent_v0` は、現時点では以下の用途に限定して使うのが妥当である。

- 調教面の補助 Agent として独立保存する
- Article / Validation で補助材料として使う
- 将来の supervisor や統括 Prediction で参照候補にする

まだ行わないこと:

- `strength_score` への直接統合
- ROI 基準での閾値最適化
- course_type / distance をまたいだ時計序列化

先に進める前提条件:

- confidence 帯の再設計
- raw_score の高得点寄り是正
- 中央 / 地方や期間差を含む coverage の解釈整理

---

## 19. v0.1.1 JRA-Only Adjustment Note (2026-07-09)

`workout_score_v0.1.1` では、欠損対策ではなく score shape の軽い調整だけを行った。

- unknown の扱いは据え置き
- `raw_score / normalized_score / rank = NULL` を維持
- 調整対象は `agent_scores.confidence` と `raw_score` の形状のみ
- 評価の主軸は引き続き `jra_only` summary

### 19.1 Confidence tightening

`confidence = 0.9` は以下をすべて満たす場合に限定した。

- `workout_feature_confidence >= 0.9`
- `workout_count_7d >= 2`
- `workout_count_14d >= 3`
- `latest_time` がある
- `latest_last_1f` がある
- `latest_course_type != UNKNOWN`
- `latest_distance >= 6`

これにより、データ充足度が高いだけで 0.9 に張り付く状態を避け、`0.8` と `0.9` の差を少し明確にした。

### 19.2 Score compression

`raw_score` は race 内順位を大きく崩さない範囲で軽く圧縮した。

- 旧: `raw_score = weighted_score`
- 新: `raw_score = clamp(10 + weighted_score * 0.80, 10, 90)`

目的は以下の2点。

- 高得点側への偏りを少し弱める
- 補助 Agent として解釈しやすい分布に寄せる

### 19.3 JRA-only summary comparison

期間: `2021-01-01` 〜 `2026-07-08`

- v0.1.0 `confidence = 0.9`: `208,639 / 263,827 = 79.1%`
- v0.1.1 `confidence = 0.9`: `41,282 / 263,827 = 15.6%`
- v0.1.0 raw_score avg: `83.9929`
- v0.1.1 raw_score avg: `77.1944`
- v0.1.0 raw_score max: `96.5`
- v0.1.1 raw_score max: `87.2`
- unknown_rate: `0.0695 -> 0.0695` で不変
- scored_count: `245,479 -> 245,479` で不変

順位系の成績はほぼ不変だった。

- workout_rank_1 win_rate: `0.0812 -> 0.0812`
- workout_rank_1 place_rate: `0.2369 -> 0.2369`
- workout_rank_top3 win_rate: `0.0798 -> 0.0798`
- workout_rank_top3 place_rate: `0.2371 -> 0.2371`

現時点の解釈:

- v0.1.1 は coverage を壊さずに confidence と raw_score の形状だけを調整できている
- ranking power を上げる調整ではなく、補助 Agent として見やすい分布へ寄せる調整として妥当
- 今後の比較・統合判断は `jra_only` を主軸に行い、地方含む summary は coverage 監視用途に留める
## Specialist Article Compatibility (2026-07-12)

`workout_agent_v0` now supports standalone specialist article generation.

Implemented behavior:

- Saves both `agent_scores` and `agent_predictions`.
- Uses `agent_predictions.mark` for workout-specific marks.
- Stores generic article-compatible metadata:
  - `strength_score` = workout score
  - `strength_rank` = workout rank
  - `normalized_score`
  - `feature_confidence`
- Stores workout-specific metadata in `metadata_json`:
  - `workout_score`
  - `workout_rank`
  - `latest_workout_date`
  - `days_since_latest_workout`
  - `workout_count_7d`
  - `workout_count_14d`
  - `workout_count_30d`
  - `latest_course_type`
  - `latest_distance`
  - `latest_time`
  - `latest_last_3f`
  - `latest_last_1f`
  - `workout_intensity_score`
  - `workout_freshness_score`
  - `workout_feature_confidence`
  - `workout_agent_confidence`
  - `workout_comment`
- Article preview can be generated with `--agent-id workout_agent_v0`.

Interpretation:

- This is a specialist workout-condition opinion, not the integrated final prediction.
- Workout score is still supplemental and should not be treated as the main prediction score.
- Cross-course and cross-distance workout clock comparison remains intentionally weak.
- The supervisor / integrated prediction remains future work.
