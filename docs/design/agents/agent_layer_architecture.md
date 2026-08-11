# Agent Layer Architecture

## 1. 目的

このドキュメントは、競馬メディア基盤における Agent 層の責務を再定義する。

本プロジェクトでは、単に1つの予想スコアを出すのではなく、複数の専門視点を持つ予想キャラクターと、それらを束ねる統括Agentを前提にする。

ただし、思想を実装へ無理に押し込まない。各層の責務を分離し、Feature / Score / Character Prediction / Supervisor / Article / Validation が疎結合に接続できる構造を優先する。

## 1.1 メディアとしての基本コンセプト

本プロジェクトの主目的は、予想精度だけを最大化することではない。

AIキャラクターたちがそれぞれ独自の視点を持ち、同じレースをどう見るかを読者に伝えることで、競馬の楽しさを広げるメディアコンテンツを作ることを重視する。

そのため、Agent 層では以下を守る。

- 予想精度は重要だが、唯一の価値指標にしない
- 各キャラクターの専門視点、考え方、迷い方が伝わることを重視する
- 的中・不的中だけでなく、「なぜそう見たか」を読める形にする
- スコアはキャラクターの判断材料であり、記事本文では読者に分かる言葉へ翻訳する
- キャラクター性のために、入力データにない事実や根拠を作らない
- Validation は改善のために使うが、短期的なROI最適化へ寄せすぎない

## 2. 全体像

今後のAgent層は、以下の4層に分ける。

```text
Feature Layer
  -> Score Agent Layer
  -> Character Prediction Agent Layer
  -> Supervisor Agent Layer
  -> Article / Media Layer
```

### Feature Layer

Core DB から、レース前に利用可能な特徴量を作る。

例:

- `runner_feature_time_index`
- `runner_feature_condition`
- `runner_feature_pace`
- `runner_feature_pedigree`
- `runner_feature_workout`

Feature Layer は予想印を打たない。あくまで入力材料を保存する。

### Score Agent Layer

専門Featureをもとに、専門スコアを出す層。

例:

- `index_agent_v0`
- `pace_agent_v0`
- `condition_agent_v0`
- `pedigree_agent_v0`
- `workout_agent_v0`

Score Agent は「その専門視点ではどう見えるか」を保存する。現時点の実装はこの層に近い。

Score Agent の出力は以下に保存する。

- `agent_scores`
- `agent_predictions`

ただし、Score Agent の `mark` は専門視点の暫定印であり、最終的なメディア用予想とは分けて考える。

### Character Prediction Agent Layer

予想キャラクターが、複数のScore Agent出力を読み、自分の得意分野を重視して予想を組み立てる層。

例:

- 指数重視キャラ
- 血統重視キャラ
- ペース重視キャラ

重要なのは、キャラクターAgentは単一スコアだけを読むのではなく、複数の専門スコアを参照すること。

例:

```text
指数重視キャラ:
  index_score を主軸にする
  pace / condition / pedigree / workout も補助的に見る
  ただし最終判断は指数寄りにする
```

### Supervisor Agent Layer

各Character Prediction Agentの予想を見て、総合的に判断する層。

Supervisor は専門Featureを直接見ることもできるが、主な入力は Character Prediction Agent の予想とする。

目的:

- 各キャラの本命・相手・穴馬を比較する
- 意見の一致 / 対立を見る
- 総合印を作る
- 記事向けの統括コメント材料を作る

### Article / Media Layer

保存済み予想を記事・台本・キャラクター発話などに変換する層。

Article Layer は予想スコアを再計算しない。保存済みのPrediction結果とmetadataを読み、表示・表現へ変換する。

## 3. 現行実装との対応

現時点の主要実装は以下のように整理する。

| 現行要素 | 位置づけ |
|---|---|
| `runner_feature_time_index` | Feature Layer |
| `runner_feature_condition` | Feature Layer |
| `runner_feature_pace` | Feature Layer |
| `runner_feature_pedigree` | Feature Layer |
| `runner_feature_workout` | Feature Layer |
| `index_agent_v0` | Score Agent Layer |
| `pace_agent_v0` | Score Agent Layer |
| `condition_agent_v0` | Score Agent Layer |
| `pedigree_agent_v0` | Score Agent Layer |
| `workout_agent_v0` | Score Agent Layer |
| `supervisor_agent_v0` | Supervisorの初期実装 |
| `racecard_prediction_v0.1.0` | 出馬表ベース正式予想run |
| `article_input_builder` | Article / Media Layer |

今後は、Score Agent の上に Character Prediction Agent を追加する。

## 4. Data Flow

レース前の実運用フローは以下とする。

```text
JV-Link
  -> sync-entries
  -> racecard_snapshots / racecard_entries
  -> Score Agents
  -> agent_scores / agent_predictions
  -> Character Prediction Agents
  -> agent_scores / agent_predictions
  -> Supervisor Agent
  -> agent_scores / agent_predictions
  -> Article Input
  -> Ollama / Template Writer
  -> WordPress draft
```

レース後の速報・検証フローは以下とする。

```text
sync-quick-results
  -> quick_result_*
  -> quick_validation_*
  -> quick review article
```

正式結果更新後の検証フローは以下とする。

```text
weekly official result update
  -> Core results / payouts
  -> Feature regeneration or incremental generation
  -> official validation
```

## 5. 保存方針

### prediction_runs

`prediction_runs` は、予想生成の実行単位を表す。

想定するrun種別:

- Score Agent run
- Character Prediction Agent run
- Supervisor Agent run
- Racecard formal prediction run

`run_mode` で用途を区別する。

例:

- `manual_index_score`
- `manual_pace_score`
- `racecard_formal_prediction`
- `character_prediction`
- `supervisor_prediction`

### agent_scores

馬ごとの数値スコアを保存する。

主な責務:

- `raw_score`
- `normalized_score`
- `rank`
- `confidence`
- `score_version`
- `feature_version`

Score Agent / Character Agent / Supervisor Agent のいずれも保存先として利用できる。

### agent_predictions

馬ごとの予想判断を保存する。

主な責務:

- `mark`
- `predicted_rank`
- `evaluation_summary`
- `positive_reasons`
- `negative_reasons`
- `recommended_flag`
- `hidden_pick_flag`
- `confidence`
- `metadata_json`

Article / Validation は、原則として `agent_predictions` を読む。

## 6. Score Agent と Character Agent の違い

| 項目 | Score Agent | Character Prediction Agent |
|---|---|---|
| 主目的 | 専門スコアの保存 | キャラクター視点の予想 |
| 入力 | 主にFeature | 複数Score Agentの出力 |
| 出力 | 専門score / rank / confidence | mark / reasons / character_score |
| 記事での扱い | 根拠素材 | キャラクターの予想意見 |
| Validation | 専門軸の有効性確認 | 予想キャラとしての成績確認 |

## 7. Character Agent の基本方針

Character Agent は、以下を満たす。

- 複数Score Agentの出力を読む
- 自分の専門軸を最も重視する
- 他Scoreは補助材料として扱う
- 得意分野・不得意分野をmetadataに残す
- Article向けに評価ポイント・マイナスポイントを出す
- 元の専門スコアを上書きしない

## 8. Supervisor Agent の基本方針

Supervisor Agent は、最終予想を出す。

主な入力:

- Character Agent の印
- Character Agent のconfidence
- Character Agent 間の合意 / 対立
- 必要に応じてScore Agentの生スコア

Supervisor は各専門家の意見を見た上で、総合判断を行う。

## 9. Articleとの関係

Article Layer は、以下を受け取る。

- レース情報
- Supervisorの総合印
- Character Agent別の意見
- Score Agent由来の根拠
- 注意点
- confidence

記事本文生成は、Template / Ollama / WordPress 投稿と分けて考える。

## 10. Out of Scope

このドキュメントでは以下を扱わない。

- 個別キャラクターの口調
- 個別Agentの重み設定
- LLMプロンプト詳細
- WordPress投稿仕様
- ROI最適化
- 機械学習モデル設計

これらは別ドキュメントで扱う。

## 11. 次に作る設計書

最低限必要な次ドキュメント:

- `docs/design/agents/character_agents/common_character_agent_design.md`
- `docs/design/agents/character_agents/index_character_agent_v0.md`
- `docs/design/agents/supervisor_agent_v1_design.md`
- `docs/design/article/agent_article_input_v1.md`
