# Expert / Supervisor Agent Architecture

## 1. Purpose

この文書は、現在の競馬メディア基盤における Agent 構成を、実装済みの状態を踏まえて整理し直すための基準文書である。

このプロジェクトで目指す Agent 構成は、単一の予想ロジックですべてを決める形ではない。
複数の「専門家 Agent」がそれぞれの得意分野から予想を出し、その後段に「統括 Agent」がいて、専門家 Agent の予想を見たうえで総合判断する形を採る。

この文書では、以下を整理する。

- 専門家 Agent と統括 Agent の責務
- 予想出力と記事出力の関係
- 現在どこまで実装済みか
- 今後どの順番で広げるべきか

## 2. Target Model

目指す構成は以下である。

1. 専門家 Agent が単独で予想する
2. 各専門家 Agent が単独で記事素材を出せる
3. 必要なら各専門家 Agent ごとに単独記事を生成できる
4. 統括 Agent が複数専門家 Agent の結果を見て総合予想する
5. 統括 Agent が総合予想記事を生成する

イメージ:

```text
Core / Feature Data
  -> index expert
  -> pedigree expert
  -> pace expert
  -> workout expert
  -> condition expert
  -> (future experts)

specialist predictions
  -> specialist article inputs
  -> specialist articles

specialist predictions
  -> supervisor input
  -> supervisor prediction
  -> supervisor article input
  -> supervisor article
```

## 3. Core Principle

この構成で重要なのは、思想をそのまま密結合な実装に押し込まないことである。

守るべき原則:

- Feature と Agent の責務を混ぜない
- Agent と Article の責務を混ぜない
- Article 用の文言生成を Agent ロジックへ密結合させない
- 専門家 Agent はまず独立保存・独立検証できる形にする
- 統括 Agent は、専門家 Agent が揃った後に後段として作る
- 新 Feature をいきなり `strength_score` に混ぜない

## 4. Agent Layers

### 4.1 Specialist Agents

各分野の見方で予想する Agent。

役割:

- 自分の得意分野に基づく score を出す
- race 内順位を出す
- 必要なら単独の印や理由を作る
- 保存済み run として Validation できる
- 将来は単独記事用の素材を出せる

### 4.2 Supervisor Agent

複数の専門家 Agent の結果を見て、総合判断を行う Agent。

役割:

- 専門家 Agent の score / rank / confidence / disagreement を受け取る
- 総合予想の score / rank / mark を出す
- 総合予想記事用の素材を出す

非役割:

- Raw Data を直接読むこと
- JV-Link 由来の事実テーブルを上書きすること
- 専門家 Agent のロジックを内部で再実装すること

## 5. Current Mapping

現在の実装を、このモデルに対応づけると以下のようになる。

### 5.1 Implemented Specialist Agents

- `index_agent_v0`
  - Time Index 系の事前特徴量を主軸にした専門家 Agent
  - 予想保存済み
  - Validation 済み
  - Article 入力 / 記事 preview まで接続済み

- `workout_agent_v0.1.1`
  - 調教材料の充足度・順調度を見る補助 Agent
  - 独立 score 保存済み
  - summary / validation 観察済み
  - Article では補助素材として一部接続済み

- `condition_agent_v0`
  - コース・距離帯・馬場寄りの条件適性を見る補助 Agent
  - 独立 score 保存済み
  - summary / validation 観察済み
  - まだ単独記事ルートは未接続

- `pedigree_agent_v0.1.1`
  - 父 / 母父ベースの血統適性を見る補助 Agent
  - 独立 score 保存済み
  - summary / validation 観察済み
  - まだ単独記事ルートは未接続

- `pace_agent_v0.1.2`
  - ペース想定と脚質相性を見る補助 Agent
  - 独立 score 保存済み
  - summary / validation 観察済み
  - まだ単独記事ルートは未接続

### 5.2 Not Yet Implemented

- `supervisor_agent_v0`
  - 未実装

- 専門家 Agent ごとの単独記事 generation
  - `index_agent_v0` 相当のルートが最も進んでいる
  - それ以外の専門家 Agent は、まだ記事素材設計を広げる前段

## 6. Prediction Output Model

この構成では、Prediction の出力は大きく 3 層に分かれる。

### 6.1 Specialist Score Output

専門家 Agent の生スコア出力。

保存先:

- `agent_scores`

持つもの:

- `prediction_run_id`
- `agent_id`
- `race_id`
- `horse_id`
- `raw_score`
- `normalized_score`
- `rank`
- `confidence`
- `score_version`
- `feature_version`

### 6.2 Specialist Opinion Output

専門家 Agent の印・理由・コメント素材。

保存先:

- `agent_predictions`

持つもの:

- `mark`
- `predicted_rank`
- `evaluation_summary`
- `positive_reasons`
- `negative_reasons`
- `recommended_flag`
- `hidden_pick_flag`
- `eliminate_flag`
- `metadata_json`

注記:

- 現在この層まで十分に使っているのは `index_agent_v0`
- 他の専門家 Agent は、まず `agent_scores` 主体で観察している

### 6.3 Supervisor Output

統括 Agent の総合予想出力。

想定保存先:

- `agent_scores`
- `agent_predictions`

方針:

- `agent_id = supervisor_agent_v0`
- 専門家 Agent と同じ Prediction 層に保存する
- ただし入力は Core / Feature の直接再計算ではなく、専門家 Agent の保存済み出力を主に参照する

## 7. Article Output Model

この構成では、Article は Agent と分離する。

### 7.1 Specialist Article

各専門家 Agent ごとの単独記事。

例:

- 指数予想記事
- 血統予想記事
- ペース予想記事
- 調教補助コメント付き記事

必要条件:

- `prediction_run_id + race_id + agent_id` で記事入力を作れること
- Agent 固有の根拠を Article input に安定して渡せること

### 7.2 Supervisor Article

統括 Agent による総合予想記事。

必要条件:

- 複数専門家 Agent の結果をまとめた supervisor input を作れること
- 総合印と、専門家間の一致 / 不一致を言語化できること

## 8. What Is Already On The Rail

このプロジェクトは、上記レールに対して以下までは乗っている。

- Core DB は安定している
- Feature 層は専門分野ごとに分かれ始めている
- 複数の専門家 Agent が独立 score として保存できる
- run 単位で追跡できる
- Validation の基盤がある
- Article 入力層が分離されている

つまり、

- 専門家 Agent を並列に増やす
- その後に統括 Agent を作る

という順番に無理なく進める状態にある。

## 9. What Is Not Yet Complete

まだ未完了なのは以下である。

- 各専門家 Agent が単独で `agent_predictions` まで十分に持つこと
- 各専門家 Agent が単独記事 input を安定して出せること
- `supervisor_agent_v0` の入力仕様
- `supervisor_agent_v0` の保存仕様
- 統括記事ルート

## 10. Recommended Naming Alignment

既存 docs には旧名称や構想段階の表現が残っているため、今後は以下へ寄せる。

- `index expert` -> `index_agent_v0`
- `course_going` -> `condition_agent_v0`
- `pace` -> `pace_agent_v0`
- `pedigree` -> `pedigree_agent_v0`
- `workout` -> `workout_agent_v0`
- `chief` -> `supervisor_agent_v0`

`time_index` は今後、独立 expert 名というより、`index_agent` の主要材料として扱う方が自然である。

## 11. Recommended Build Order From Here

今後の順序としては以下が自然である。

1. 各専門家 Agent を MVP として揃える
2. 各専門家 Agent の Article input 互換を揃える
3. 各専門家 Agent の Validation 比較を揃える
4. `supervisor_agent_v0` の設計に入る
5. 総合予想の保存と Validation を作る
6. 統括記事ルートへ進む

## 12. Immediate Interpretation

現時点の解釈を一言で言うと、こうである。

このプロジェクトは、

- すでに「専門家 Agent を独立保存・独立検証する」レールに乗っている
- まだ「統括 Agent が専門家 Agent を束ねる」段階には入っていない

したがって次の中心課題は、

- 専門家 Agent の器を揃えること
- その後に統括 Agent を作ること

である。

## 13. Specialist Article Compatibility Matrix

ここでは、「各専門家 Agent が単独記事へ進める準備がどこまでできているか」を整理する。

判定軸:

- `score save`
  - `agent_scores` に独立保存できるか
- `prediction save`
  - `agent_predictions` に印・理由まで保存できるか
- `article input compatible`
  - `prediction_run_id + race_id + agent_id` で Article input を安定生成できるか
- `article preview ready`
  - 記事 preview / save まで素直につながるか

### 13.1 Current State

| agent | score save | prediction save | article input compatible | article preview ready | notes |
|---|---|---|---|---|---|
| `index_agent_v0` | yes | yes | yes | yes | 現在の主系統 |
| `workout_agent_v0.1.1` | yes | yes | yes | yes | standalone workout article route implemented; still supplemental |
| `condition_agent_v0` | yes | yes | yes | yes | standalone condition article route implemented |
| `pedigree_agent_v0.1.1` | yes | yes | yes | yes | standalone pedigree article route implemented |
| `pace_agent_v0.1.2` | yes | yes | yes | yes | first non-index specialist article route; stores `agent_predictions` |
| `supervisor_agent_v0` | no | no | no | no | 未実装 |

### 13.2 Interpretation

現状の Article 層は、`agent_id` を切り替えて読む器はすでにある。
しかし、実際に単独記事へつなげるには、少なくとも以下が必要である。

- `agent_predictions` がその Agent に対して保存されていること
- `evaluation_summary / positive_reasons / negative_reasons` が Agent の見方に沿って入っていること
- `mark` が単独記事として自然な粒度で付与されていること
- `metadata_json` に記事表示へ使う補助値が入っていること

つまり、今の不足は Article 側の器よりも、各専門家 Agent の opinion 出力側にある。

## 14. What “Article Compatible” Means

各専門家 Agent を単独記事可能とみなすための最低条件を固定する。

### 14.1 Minimum Input Contract

以下を `prediction_run_id + race_id + agent_id` で読めること。

- race 基本情報
- horse ごとの score / rank
- mark
- confidence
- evaluation_summary
- positive_reasons
- negative_reasons
- metadata_json による補助値

### 14.2 Recommended Agent-Specific Metadata

各専門家 Agent は、Article 側へ以下のような「その Agent らしい補助材料」を渡せるのが望ましい。

- `index_agent`
  - `strength_score`
  - `value_score`
  - `feature_confidence`
  - `recent_n_runs`
  - `days_since_last_race`

- `workout_agent`
  - `workout_score`
  - `workout_rank`
  - `workout_feature_confidence`
  - `latest_course_type`
  - `days_since_latest_workout`

- `condition_agent`
  - `condition_score`
  - `same_condition_runs`
  - `similar_condition_runs`
  - `going_fit_score`
  - `condition_feature_confidence`

- `pedigree_agent`
  - `pedigree_score`
  - `sire_surface_fit_score`
  - `bms_surface_fit_score`
  - `similar_pedigree_runs`
  - `pedigree_feature_confidence`

- `pace_agent`
  - `pace_score`
  - `expected_pace_type`
  - `preferred_pace_type`
  - `pace_match_score`
  - `style_advantage_score`
  - `pace_feature_confidence`

## 15. Recommended Rollout For Specialist Articles

統括 Agent に進む前に、各専門家 Agent を単独記事可能へ寄せる順序は以下が自然である。

1. Article reader / builder を `agent_id` で素直に切り替えられる前提として固定する
2. `index_agent_v0` を基準実装として扱う
3. `pace_agent_v0` の単独 opinion 保存と article preview は実装済み
4. `pedigree_agent_v0` の単独 opinion 保存と article preview は実装済み
5. `condition_agent_v0` の単独 opinion 保存と article preview は実装済み
6. `workout_agent_v0` の単独 opinion 保存と article preview は実装済み
5. `condition_agent_v0` に単独 opinion 保存を追加する
6. `workout_agent_v0` は単独本命記事ではなく補助コメント Agent として扱う
7. その後、専門家 Agent 比較記事または supervisor 設計へ進む

### 15.1 Why Pace and Pedigree First

- `pace` と `pedigree` は「専門家らしさ」が記事に出しやすい
- `condition` はやや地味だが、補助的な適性記事として成立しうる
- `workout` は現時点では主予想より補足コメント材としての性格が強い

## 16. Immediate Next Build Target

この文書を前提にした次の具体タスクは以下とする。

1. Article reader / builder の複数 Agent 対応方針を固定
2. `pace_agent_v0` の単独 `agent_predictions` 設計
3. `pedigree_agent_v0` の単独 `agent_predictions` 設計
4. 各専門家 Agent の article preview CLI 要件を揃える

現時点では、統括 Agent よりも先に、専門家 Agent の単独記事互換を揃える方が自然である。
