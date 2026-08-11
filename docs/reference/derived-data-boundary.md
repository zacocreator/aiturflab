# 派生データの保存境界

この文書は、「何を DB に常設保存し、何を Agent 側で都度計算するか」の境界を固定するためのメモです。

## 結論

- DB に常設保存する
  - 生データ
  - そのレース結果に対して一意に決まる派生値
  - 再利用価値が高く、定義が安定している基準値
- DB に常設保存しない
  - 予想時点や解釈に依存する条件集計
  - Agent ごとの見方で変わる適性評価
  - 将来チューニングで定義が揺れやすい集計値

## 保存してよいもの

### 1. 生データ

- `races`
- `entries`
- `results`
- `horses`
- `body_weights`
- `workouts`
- `payouts`

これらは JV-Link / JRA-VAN 由来の原本データです。

### 2. 結果固定の派生データ

- `result_time_index_scores`
- `time_index_baselines`

これらは「そのレースで実際に走った結果」や、その集合から作る基準値です。  
定義が明確で、再利用価値も高いため、DB に置く意味があります。

## 常設保存しないもの

### 1. 条件実績集計

例:

- その馬のコース実績
- 距離帯実績
- 馬場適性実績
- 類似条件実績

これらは次の要素で値が変わります。

- どの時点で集計するか
- どの条件粒度で切るか
- 類似条件をどう定義するか
- 集計結果をどう解釈するか

つまり、固定事実ではなく「予想時点の集計値」です。

### 2. Agent の解釈結果

例:

- `condition_match_score`
- `pace_match_score`
- `pedigree_evidence_score`
- Agent の `comment` や `confidence`

これらは Agent のロジック変更で意味が変わるため、主データとしては持ちません。

## 今回の判断

### `runner_feature_condition`

`runner_feature_condition` は常設の主テーブルとしては採用しません。

扱いは次のどちらかです。

- 廃止対象
- 一時キャッシュ用途に限定

少なくとも「DB の基本構成として長期保存するテーブル」には置きません。

### `runner_feature_pedigree`

血統のサンプル数のようなものも、条件実績集計に近い性質があるため、本採用は保留です。  
ただし血統マスタそのものは生データとして保持します。

## Agent 側へ寄せるもの

今後は次を Agent 側で raw data から計算します。

- コース実績
- 距離適性の見方
- 芝ダート適性の見方
- 馬場状態適性の見方
- 類似条件の定義
- 得意不得意の解釈

ここは DB で固定せず、Agent の改善余地として残します。

## DB の推奨レイヤ

### Layer 0

生データ

### Layer 1

結果固定の派生データ

- `result_time_index_scores`
- `time_index_baselines`

### Layer 2

必要なら一時計算・一時キャッシュ

- `runner_feature_*`
- `agent_scores`
- `agent_predictions`
- `prediction_results`

ただし Layer 2 は本採用前提ではなく、検証用途として扱います。

## 実務上の方針

当面の方針は次です。

1. `results` を基準に実走指数を整備する
2. `time_index_baselines` を保持する
3. 条件実績のような時点依存集計は Agent 側計算へ戻す
4. DB には「固定事実」と「結果固定派生」を優先して残す
