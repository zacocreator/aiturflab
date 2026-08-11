# Common Character Agent Design

## 1. 目的

このドキュメントは、Character Prediction Agent の共通設計を定義する。

Character Prediction Agent は、専門Score Agentの出力を読み、キャラクターごとの判断方針に沿って予想を作る層である。

Score Agent は「専門スコアを出す人」、Character Agent は「専門スコアを解釈して予想する人」と位置づける。

## 2. Character Agent の責務

Character Agent の責務は以下。

- 複数の専門Scoreを読む
- 自分の得意分野を重視して予想する
- `character_score` を作る
- race内rankを作る
- 印を打つ
- 評価理由・マイナス理由を保存する
- Article / Supervisor が読みやすいmetadataを残す

本線では、正式な予想印は Character Agent 以降が出す。
Score Agent が持つ `mark` は、専門スコア確認・開発中のpreview・内部比較用の参考値として扱い、WordPress記事や正式Validationの主入力にはしない。

やらないこと:

- Core DBを直接更新しない
- Featureを再生成しない
- Score Agentの出力を上書きしない
- WordPress投稿を直接行わない
- LLM本文生成を直接行わない

## 3. 入力

Character Agent は、原則として保存済みの `agent_scores / agent_predictions` を読む。

主な入力:

- `index_agent_v0`
- `pace_agent_v0`
- `condition_agent_v0`
- `pedigree_agent_v0`
- `workout_agent_v0`

読み込む主な項目:

- `raw_score`
- `normalized_score`
- `rank`
- `confidence`
- `mark`
- `metadata_json`
- `evaluation_summary`
- `positive_reasons`
- `negative_reasons`

## 4. 出力

Character Agent も既存のPrediction層へ保存する。

### agent_scores

保存する主な値:

- `raw_score`: `character_score`
- `normalized_score`: race内正規化スコア
- `rank`: character視点の順位
- `confidence`: character予想としてのconfidence
- `score_version`: character agentのscore version
- `feature_version`: 入力Score Agent構成のversion

### agent_predictions

保存する主な値:

- `mark`
- `predicted_rank`
- `evaluation_summary`
- `positive_reasons`
- `negative_reasons`
- `recommended_flag`
- `hidden_pick_flag`
- `eliminate_flag`
- `confidence`
- `metadata_json`

## 5. metadata_json 共通項目

`metadata_json` には、少なくとも以下を含める。

```json
{
  "agent_layer": "character_prediction",
  "character_key": "index_character",
  "character_name": "未定",
  "character_score": 0.0,
  "character_rank": 1,
  "character_confidence": 0.0,
  "primary_axis": "index",
  "score_weights": {
    "index": 0.6,
    "pace": 0.15,
    "condition": 0.1,
    "pedigree": 0.1,
    "workout": 0.05
  },
  "component_scores": {
    "index_agent_v0": null,
    "pace_agent_v0": null,
    "condition_agent_v0": null,
    "pedigree_agent_v0": null,
    "workout_agent_v0": null
  },
  "component_ranks": {},
  "component_confidences": {},
  "agreement_summary": {},
  "risk_flags": [],
  "article_points": [],
  "article_cautions": []
}
```

## 6. Score Weight の考え方

Character Agent は、複数Scoreを重み付きで見る。

ただし、重みは「予想思想」であり、FeatureやScore Agentの定義ではない。

例:

```text
index_character:
  index: 0.60
  pace: 0.15
  condition: 0.10
  pedigree: 0.10
  workout: 0.05
```

この重みは初期値であり、Validationを見ながら調整する。

## 7. Confidence の扱い

Character Agent のconfidenceは、単純なスコア高さではない。

以下を組み合わせる。

- 主軸Score Agentのconfidence
- 補助Score Agentのcoverage
- 各Agentの意見一致度
- unknownの少なさ
- レースの不確実性

例:

```text
character_confidence
  = primary_axis_confidence * 0.6
  + component_coverage_score * 0.2
  + agreement_score * 0.2
```

unknown は低評価ではなく「評価不能」として扱う。

## 8. 印ルール共通方針

印は Character Agent ごとに調整してよいが、共通の意味は維持する。

| mark | 意味 |
|---|---|
| ◎ | キャラ視点の本命 |
| ○ | 相手筆頭 |
| ▲ | キャラ視点で強く拾う馬 |
| △ | 押さえ |
| ☆ | 穴・注目 |

`danger_flag` はv0では主要印に含めない。必要なら `metadata_json.risk_flags` に残す。

## 9. Article向け出力

Character Agent は記事本文を書かない。

代わりに、Article Layer が使える素材を保存する。

保存すべき素材:

- 評価ポイント
- マイナスポイント
- キャラらしい注目理由
- confidenceが低い理由
- 他Agentと意見が割れている点

保存先:

- `evaluation_summary`
- `positive_reasons`
- `negative_reasons`
- `metadata_json.article_points`
- `metadata_json.article_cautions`

## 10. Validation 方針

Character Agent は、Score Agentとは別にValidationする。

確認する指標:

- ◎ 勝率 / 複勝率
- ○ 勝率 / 複勝率
- ▲ / ☆ の妙味
- 印内3着以内率
- confidence帯別成績
- 主軸Scoreが効いているか
- 補助Scoreを入れたことで悪化していないか
- Supervisorへ渡す価値があるか

ROI最適化は初期MVPでは目的にしない。

## 11. Racecard Formal Prediction との関係

実運用では、`racecard_entries` を入力にした正式予想runを作る。

Character Agent も、このracecard formal prediction runの中で保存できるようにする。

```text
racecard_entries
  -> Score Agents
  -> Character Agents
  -> Supervisor Agent
  -> Article
```

記事は2系統を持つ。

- Character Agent記事: 指数の人、血統の人、展開の人、条件の人、調教の人など、各キャラクターの視点で1レース分の予想を作る。
- Supervisor記事: 各Character Agentの予想を比較し、統括キャラクターとして総合予想を作る。

Article Layer は `prediction_run_id + race_id + agent_id` を指定して、どのキャラクターの記事でも生成できるようにする。
WordPress投稿時は `agent_id`, `character_key`, `article_type` をmetaに保存し、同一レース内で複数キャラクター記事が共存できるようにする。

## 12. Out of Scope

この共通設計では以下を決めない。

- 個別キャラクターの口調
- 個別キャラクターの名前
- 個別Agentの重み詳細
- LLMプロンプト
- WordPress投稿仕様
- Supervisorの統合ロジック詳細

これらは個別設計書で扱う。
