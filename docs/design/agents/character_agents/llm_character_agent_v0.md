# LLM Character Agent v0 Design

## 1. 目的

`llm_character_agent_v0` は、保存済みScore Agentの出力だけを入力として、LLMが予想印と理由を組み立てるCharacter Agent基盤である。

既存のルールベースCharacter Agentは維持する。ただし、メディア上の本線は「キャラクターがスコアを読み、予想として判断する」方向に寄せる。

そのため、まず指数担当キャラクターのLLM版として `index_llm_character_agent_v0` を追加し、Score Agent出力を読ませたうえで、印・順位・理由をLLMに判断させる。

## 2. Agent基本情報

| 項目 | 値 |
|---|---|
| agent_id | `index_llm_character_agent_v0` |
| agent_layer | `llm_character_prediction` |
| character_key | `index_character` |
| character_name | `野原 しすう` |
| primary_axis | `index` |
| score_version | `llm_character_score_v0.1.0` |
| prediction_version | `llm_character_prediction_v0.1.0` |
| prompt_version | `llm_character_prompt_v0.1.0` |
| run_mode | `llm_character_prediction` |

MVPでは `--character index` を指定すると、この設定で実行する。

## 3. 入力

LLMに渡すのは、同一Score Agent run内の以下のみ。

- レース基本情報
- 出走馬一覧
- 各馬のScore Agent別 `normalized_score`
- 各馬のScore Agent別 `rank`
- 各馬のScore Agent別 `confidence`
- Score Agentの `evaluation_summary`
- Score Agentの `positive_reasons`
- Score Agentの `negative_reasons`

LLMにはCore DBの生データ、過去結果、払戻、Validation結果を渡さない。

## 4. 出力

LLMはJSONのみを返す。

```json
{
  "race_id": "",
  "agent_id": "llm_character_agent_v0",
  "predictions": [
    {
      "horse_id": "",
      "mark": "◎",
      "predicted_rank": 1,
      "confidence": 0.0,
      "evaluation_summary": "",
      "positive_reasons": [],
      "negative_reasons": []
    }
  ]
}
```

## 5. 安全ルール

- 入力にない馬を出さない
- 入力にない事実を追加しない
- 出力はJSONのみ
- `◎` は最大1頭
- `○` は最大1頭
- `▲` は最大1頭
- `△` は最大3頭
- `☆` は最大1頭
- `predicted_rank` は重複させない
- `confidence` は0.0〜1.0
- JSON schemaに違反した場合は保存しない
- LLMが出した数値スコアはそのまま信用せず、保存用 `raw_score` は `predicted_rank` と `confidence` からPython側で計算する
- `condition_agent_v0` は「条件適性」、`workout_agent_v0` は「調教材料」として扱う
- 「状態が良い」「上積み」「一変」「主導権」「有利な流れ」など、入力スコアから直接確認できない表現は禁止する
- `confidence` などの内部フィールド名は理由文に出さず、「材料がそろっている」「材料が薄い」など読者向けに言い換える

## 6. 保存方針

保存先は既存Prediction層。

- `agent_scores`
- `agent_predictions`

`metadata_json` には以下を入れる。

```json
{
  "agent_layer": "llm_character_prediction",
  "character_key": "llm_character",
  "llm_model": "gemma4:31b-cloud",
  "prompt_version": "llm_character_prompt_v0.1.0",
  "source_prediction_run_id": "",
  "input_score_summary": {},
  "llm_raw_output": {},
  "validation_warnings": []
}
```

## 7. Articleとの関係

Article Layerは通常通り `prediction_run_id + race_id + agent_id` で読む。

LLM Character Agentは、予想判断にもLLMを使うため、記事生成LLMとは別段階として扱う。

```text
Score Agent
  -> LLM Character Agent
  -> Structured Article
  -> Ollama Article Writer
  -> WordPress
```

## 8. MVPでやらないこと

- LLMに自由に過去データを検索させる
- LLMに買い目金額を自由決定させる
- LLM出力をschema検証なしで保存する
- ルールベースCharacter Agentを置き換える
- Supervisor Characterに自動統合する

## 9. 実装順

1. LLM入力JSON builder
2. Ollama preview CLI
3. JSON schema検証
4. 1レースpreview
5. `agent_scores / agent_predictions` 保存
6. Article preview接続
7. ルールベースCharacterとの比較
