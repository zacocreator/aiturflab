# Time Index Calculation Rules

## 1. 目的

本ドキュメントでは、本システムにおける Time Index の計算ルール案を定義する。

Time Index は、過去レースにおける各馬の走破内容を数値化し、指数予想屋さんや統括さんが参照するための Result Feature である。

本ドキュメントは、実装前の v0.1 設計案として作成する。

実際のデータ品質、取得可能な項目、検証結果に応じて、後続フェーズで計算式や補正ルールを調整する。

---

## 2. Time Index の位置づけ

Time Index は、Core Database のレース結果をもとに生成される Result Feature である。

```text
Core Database
  ↓
Result Feature
  ↓
result_time_index_scores
  ↓
runner_feature_time_index
  ↓
指数予想屋さん
```

Time Index は、レース結果そのものではなく、走破タイム・着差・上がり・レース条件などを評価した派生データである。

そのため、Core Database ではなく Feature Data として扱う。

---

## 3. 基本思想

Time Index は、以下の考え方で設計する。

- 速く走った馬を高く評価する
- 条件ごとの基準時計と比較する
- 着差を補正として扱う
- 上がり3Fを補助評価として扱う
- サンプル数が少ない条件では信頼度を下げる
- 将来的に馬場差・ペース差・クラス差を拡張できるようにする
- 初期実装ではシンプルな式から開始する

Time Index v0.1 では、過度に複雑な補正は行わず、以下を中心にする。

```text
基準時計との差
着差補正
上がり評価
レースレベル補正
信頼度
```

---

## 4. 使用する主なデータ

Time Index は、主に以下の Core Database を参照する。

| データ | 参照元 |
| --- | --- |
| レース日 | races |
| 競馬場 | races |
| 芝・ダート | races |
| 距離 | races |
| 馬場状態 | races |
| クラス | races |
| 出走頭数 | races |
| 走破タイム | results |
| 着順 | results |
| 着差 | results |
| 上がり3F | results |
| 人気 | results |
| 単勝オッズ | results |
| ラップ | race_laps |
| ペース情報 | race_pace_metrics |

初期実装では、必須データを以下とする。

- race_id
- horse_id
- course_name
- surface
- distance
- track_condition
- finish_seconds
- finish_position
- last3f

---

## 5. 出力先

Time Index 計算結果は、以下の Feature テーブルへ保存する。

## 5.1 time_index_baselines

条件別の基準時計を保存する。

主なカラム：

- baseline_id
- course_name
- surface
- distance
- track_condition
- race_class
- baseline_seconds
- sample_count
- from_date
- to_date
- confidence
- feature_version
- computed_at

## 5.2 result_time_index_scores

各馬の1走ごとの Time Index を保存する。

主なカラム：

- race_id
- horse_id
- baseline_id
- finish_seconds
- baseline_seconds
- base_time_score
- margin_score
- final_3f_score
- race_level_score
- time_index_score
- time_index_confidence
- feature_version
- computed_at

---

## 6. 計算の全体フロー

Time Index の計算フローは以下とする。

```text
1. 条件別に過去レースを抽出する
2. 条件別の基準時計を作成する
3. 各馬の走破タイムと基準時計を比較する
4. 着差補正を加える
5. 上がり評価を加える
6. レースレベル補正を加える
7. 信頼度を算出する
8. result_time_index_scores に保存する
```

---

## 7. 基準時計の作成

## 7.1 基準時計の定義

基準時計は、特定条件における標準的な走破タイムである。

初期実装では、以下の条件単位で作成する。

```text
course_name
surface
distance
track_condition
race_class
```

例：

```text
東京 / 芝 / 1600m / 良 / 3勝クラス
中山 / ダート / 1800m / 稍重 / オープン
```

ただし、サンプル数が不足する場合は条件を緩和する。

---

## 7.2 サンプル抽出条件

基準時計作成には、以下のレースを利用する。

- 対象日以前のレース
- 同じ競馬場
- 同じ芝・ダート
- 同じ距離
- 同じ馬場状態
- 可能であれば同じクラス
- 完走馬が一定数いるレース

除外対象：

- 中止・取消・除外馬
- finish_seconds が欠損している馬
- 極端に遅い異常値
- 障害レース
- データ欠損が多いレース

---

## 7.3 基準時計の計算方法 v0.1

初期実装では、基準時計は対象条件の勝ち馬または上位馬の走破タイムから作成する。

候補：

```text
baseline_seconds = 条件内の勝ち馬タイムの中央値
```

または、

```text
baseline_seconds = 条件内の上位3着馬平均タイムの中央値
```

v0.1 では、以下を推奨する。

```text
baseline_seconds = 条件内の勝ち馬タイムの中央値
```

理由：

- 実装が簡単
- 解釈しやすい
- 異常値にある程度強い
- 後から改善しやすい

---

## 7.4 サンプル数不足時の条件緩和

条件一致レースが少ない場合は、段階的に条件を緩和する。

優先順：

```text
1. course_name + surface + distance + track_condition + race_class
2. course_name + surface + distance + track_condition
3. course_name + surface + distance
4. surface + distance_band + track_condition
5. surface + distance_band
```

どの段階で作成した基準時計かは、confidence に反映する。

---

## 7.5 baseline confidence

基準時計の信頼度は、サンプル数と条件一致度をもとに算出する。

v0.1 では簡易ルールとする。

| 条件 | confidence |
| --- | --- |
| サンプル数 30以上 かつ 条件完全一致 | 1.0 |
| サンプル数 15以上 | 0.8 |
| サンプル数 8以上 | 0.6 |
| サンプル数 3以上 | 0.4 |
| サンプル数 3未満 | 0.2 |

---

## 8. base_time_score

base_time_score は、走破タイムと基準時計との差から算出する。

## 8.1 基本式

```text
time_diff = baseline_seconds - finish_seconds
base_time_score = 70 + (time_diff * seconds_to_point)
```

v0.1 では以下とする。

```text
seconds_to_point = 10
```

つまり、基準時計より1秒速ければ +10点、1秒遅ければ -10点。

例：

```text
baseline_seconds = 96.0
finish_seconds = 95.2
time_diff = 0.8
base_time_score = 70 + 8 = 78
```

基準値を70にする理由：

- 100点満点のように扱いやすい
- 平均的な走りを70前後に置ける
- 補正後に上下の幅を持たせやすい

---

## 8.2 スコア上限・下限

異常値の影響を抑えるため、base_time_score には上限・下限を設定する。

v0.1 では以下とする。

```text
base_time_score_min = 0
base_time_score_max = 120
```

---

## 9. margin_score

margin_score は、着差をもとにした補正スコアである。

finish_seconds が使える場合、走破タイム差にすでに着差が含まれるため、margin_score は控えめに扱う。

## 9.1 基本方針

- 勝ち馬や僅差の馬を少し加点する
- 大差負けの馬を少し減点する
- finish_seconds と重複しすぎないようにする

## 9.2 v0.1 ルール

| 着順・着差 | margin_score |
| --- | --- |
| 1着 | +3 |
| 2着 かつ 0.2秒差以内 | +2 |
| 3着 かつ 0.3秒差以内 | +1 |
| 1.0秒以上負け | -3 |
| 2.0秒以上負け | -6 |
| それ以外 | 0 |

着差が秒換算できない場合は、margin_score は 0 とする。

---

## 10. final_3f_score

final_3f_score は、上がり3Fの評価である。

## 10.1 基本方針

上がり3Fは、末脚能力や展開不利を補足するための補助スコアとして扱う。

ただし、上がりが速いだけで強いとは限らないため、Time Index 全体への影響は控えめにする。

## 10.2 v0.1 ルール

レース内の上がり順位をもとに評価する。

| 上がり順位 | final_3f_score |
| --- | --- |
| 1位 | +5 |
| 2位 | +3 |
| 3位 | +2 |
| 下位25% | -2 |
| 欠損 | 0 |
| それ以外 | 0 |

将来的には、距離・馬場・ペースを考慮した上がり評価に拡張する。

---

## 11. race_level_score

race_level_score は、そのレース自体のレベルを補正するためのスコアである。

## 11.1 基本方針

同じTime Indexでも、強い相手が揃ったレースと低レベルなレースでは評価を分けたい。

ただし、v0.1 ではレースレベル判定は難しいため、簡易的に扱う。

## 11.2 v0.1 ルール

初期実装では、race_level_score は 0 とする。

```text
race_level_score = 0
```

将来的に以下の情報を使って拡張する。

- 出走馬の過去Time Index平均
- 上位入線馬の次走成績
- クラス
- 人気馬の信頼度
- レース全体の時計水準

---

## 12. time_index_score

最終的な Time Index は以下で算出する。

```text
time_index_score =
    base_time_score
  + margin_score
  + final_3f_score
  + race_level_score
```

v0.1 では、以下の範囲に丸める。

```text
time_index_score_min = 0
time_index_score_max = 130
```

---

## 13. time_index_confidence

time_index_confidence は、そのTime Indexの信頼度を表す。

## 13.1 主な要素

- 基準時計のサンプル数
- 条件一致度
- finish_seconds の有無
- last3f の有無
- レースデータ欠損の少なさ

## 13.2 v0.1 ルール

初期実装では、基準時計の confidence をベースとする。

```text
time_index_confidence = baseline_confidence
```

ただし、以下の場合は減点する。

| 条件 | 減点 |
| --- | --- |
| last3f 欠損 | -0.1 |
| finish_seconds が推定値 | -0.2 |
| レース条件の一部欠損 | -0.1 |
| サンプル数 3未満 | -0.2 |

下限は 0.0、上限は 1.0 とする。

---

## 14. 未来情報を使わないためのルール

Time Index は過去レースの評価として保存するが、予想時に利用する場合は未来情報を使ってはならない。

## 14.1 Result Feature 作成時

レース後にそのレースの Time Index を作成すること自体は問題ない。

## 14.2 予想時利用

あるレースを予想する際は、対象レース以前に確定している過去走の Time Index のみを利用する。

```text
past_race_date < target_race_date
```

## 14.3 基準時計作成時

対象レース予想用の基準時計やAggregate Featureを作る場合は、対象レースより前のデータだけを利用する。

```text
baseline.to_date < target_race_date
```

検証の信頼性に関わるため、最重要ルールとする。

---

## 15. runner_feature_time_index への変換

result_time_index_scores に保存された過去走Time Indexは、予想時に runner_feature_time_index へ集約される。

## 15.1 集約対象

対象馬の過去走のうち、対象レース以前のものを利用する。

初期実装では直近5走を基本とする。

```text
recent_runs = latest 5 races before target_race_date
```

## 15.2 出力項目

runner_feature_time_index では、以下を生成する。

| カラム | 内容 |
| --- | --- |
| time_index_recent_mean | 直近5走平均 |
| time_index_recent_max | 直近5走最高 |
| time_index_recent_last | 前走指数 |
| time_index_trend | 近走推移 |
| time_index_std | 安定度 |
| time_index_recent_runs | 参照走数 |
| final3f_recent_mean | 上がり評価平均 |
| confidence | 信頼度 |

---

## 15.3 time_index_trend

time_index_trend は、近走指数が上向きか下向きかを表す。

v0.1 では簡易的に以下で算出する。

```text
time_index_trend = latest_time_index - oldest_time_index
```

直近走数が2走未満の場合は NULL とする。

---

## 15.4 time_index_std

time_index_std は、近走指数のばらつきを表す。

```text
time_index_std = standard_deviation(recent_time_index_scores)
```

値が小さいほど安定している。

Prediction Agent では、安定度評価として利用してよい。

---

## 16. 欠損時の扱い

## 16.1 finish_seconds 欠損

finish_seconds がない場合、Time Index は原則として作成しない。

ただし、後続で推定可能な場合は `time_index_confidence` を下げて作成してもよい。

## 16.2 baseline_seconds 欠損

基準時計が作成できない場合、Time Index は作成しない。

## 16.3 last3f 欠損

last3f が欠損している場合、final_3f_score は 0 とする。

confidence を -0.1 する。

---

## 17. 初期実装の優先度

## 17.1 優先度 高

まず実装する。

- time_index_baselines の作成
- result_time_index_scores の作成
- base_time_score
- final_3f_score
- time_index_score
- runner_feature_time_index への直近5走集約

## 17.2 優先度 中

次に実装する。

- margin_score
- baseline confidence
- time_index_confidence
- time_index_trend
- time_index_std

## 17.3 優先度 低

将来的に実装する。

- 馬場差補正
- ペース補正
- レースレベル補正
- クラス補正
- 次走成績によるレースレベル補正

---

## 18. v0.1 計算例

例：

```text
baseline_seconds = 96.0
finish_seconds = 95.2
seconds_to_point = 10

time_diff = 96.0 - 95.2 = 0.8
base_time_score = 70 + (0.8 * 10) = 78

margin_score = +2
final_3f_score = +3
race_level_score = 0

time_index_score = 78 + 2 + 3 + 0 = 83
```

---

## 19. 未確定事項

本ドキュメントは v0.1 の想定設計であり、以下は今後確認・調整する。

- 基準時計を勝ち馬中央値にするか上位3頭平均にするか
- seconds_to_point の妥当性
- 基準スコア70の妥当性
- 着差補正の重み
- 上がり補正の重み
- 馬場差補正をどう入れるか
- ペース補正をどう入れるか
- クラス補正をどう入れるか
- レースレベル補正をどう作るか
- 短距離・長距離で同じ秒差評価でよいか
- ダートと芝で同じ係数でよいか
- 新馬戦・未勝利戦をどう扱うか
- 障害レースを対象外にするか

---

## 20. 次に作成するドキュメント

本ドキュメントの次に、以下を作成する。

- condition_feature_rules.md
- pedigree_feature_rules.md
- index_agent.md
- supervisor_agent.md
