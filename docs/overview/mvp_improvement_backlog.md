# MVP Improvement Backlog

## 1. 目的

このドキュメントは、MVPとして一通り動いた後に改善したい項目を整理する。

現時点では、Data Acquisition -> Feature -> Score Agent -> Character Agent -> Supervisor -> Article -> WordPress の流れは成立している。
ただし、記事の説得力、キャラクター性、予想根拠の深さ、運用性には改善余地がある。

## 1.1 改善時に忘れない前提

このMVPは、単なる予想精度改善ツールではなく、競馬予想を題材にしたメディア基盤である。

改善時は、以下を優先する。

- AIキャラクターごとの視点の違いが伝わること
- 競馬を知らない読者にも、レースを見る面白さが伝わること
- スコアの高低だけでなく、なぜその馬を評価したのかが読めること
- 的中率やROIは確認するが、記事の価値をそれだけで判断しないこと
- Score Agent の数値は、Character Agent / Article 層で読者向けの言葉へ翻訳すること
- キャラクターの個性は出すが、未取得の事実や根拠を作らないこと

## 2. 優先度高: 予想根拠の深掘り

### 2.1 過去5走のTime Index履歴を記事入力に渡す

現状:

- `runner_feature_time_index` の集約値を使っている。
- 記事理由では `recent_5_mean`, `last_time_index_score`, `character_score`, `component_scores` などの集約済み指標が中心。
- 「指数スコアが高い」「指数順位が1位」という説明になりやすい。

改善イメージ:

- 対象馬ごとに過去5走のTime Index履歴を記事入力へ渡す。
- しすうちゃんが「5走分の指数推移」を読んだうえで、予想理由を書けるようにする。

欲しい入力例:

```json
{
  "recent_time_index_history": [
    {
      "race_id": "",
      "date": "",
      "course_name": "",
      "surface": "芝",
      "distance": 1800,
      "finish_position": 2,
      "time_index_score": 82.1,
      "confidence": 0.8
    }
  ]
}
```

記事で出したい表現:

- 「直近5走の指数は大きく崩れていない」
- 「前走だけでなく、3走前から高い水準を維持している」
- 「前走指数は高いが、5走平均では抜けていない」
- 「指数は上昇傾向だが、条件替わりは確認点」

注意:

- 過去走の事実だけを使う。
- レース映像や状態面など、未取得情報は書かない。
- 同一レース・未来情報は使わない。

### 2.2 Component score内訳の表現改善

現状:

- `score_breakdown` に指数・展開・条件・血統・調教のscore/rank/confidenceを出せるようになった。
- ただし、まだ「スコアと順位の列挙」に近い。

改善案:

- 各キャラごとに見るべき内訳を変える。
- 指数キャラは `index` を主語にし、他項目は補助材料として扱う。
- 血統キャラは `pedigree` を主語にし、指数や条件で現実性を確認する。
- 展開キャラは `pace` を主語にし、指数で能力下限を確認する。

例:

```text
指数では1位ですが、血統評価は低めです。
それでも条件と調教が上位にあり、指数の高さを支える材料はあります。
```

### 2.3 negative_reasonsの人間向け変換

現状:

- `negative_reasons` は `few_runs_penalty=5.0` のような内部表現が残ることがある。

改善案:

- 内部コードを記事用ラベルに変換する。

例:

| 内部値 | 記事表現 |
|---|---|
| `few_runs_penalty` | 指数材料が少なく、過信は禁物 |
| `long_layoff_penalty` | 休養明けで割引が必要 |
| `pace_warning` | 展開面では強く推しにくい |
| `condition_warning` | 条件面には確認点がある |

## 3. キャラクター表現

### 3.1 キャラごとの口調ルールを具体化

現状:

- `野原 しすう` の基本設定は追加済み。
- Ollamaプロンプトにも `character_profile` を渡している。
- ただし、本文への反映はまだ軽い。

改善案:

- キャラごとに以下を定義する。

```text
話し方
よく使う前置き
使わない表現
得意分野の説明パターン
不安材料の言い方
外れたときの振り返り方
```

### 3.2 キャラクター別プロンプト分離

現状:

- Ollama記事生成プロンプトは共通。

改善案:

- `index_character_agent_v0` 用
- `pedigree_character_agent_v0` 用
- `pace_character_agent_v0` 用
- `condition_character_agent_v0` 用
- `workout_character_agent_v0` 用
- `supervisor_character_agent_v0` 用

に分ける。

MVPでは共通プロンプト + `character_profile` で十分。
記事品質を上げる段階で分離する。

## 4. LLM Character Agent

### 4.1 LLM予想の判断理由をより構造化する

現状:

- `llm_character_agent_v0` はScore Agent出力だけを見て印・順位・confidence・理由を作る。
- schema検証は入っている。

改善案:

- LLM出力に `decision_factors` を追加する。

```json
{
  "decision_factors": {
    "primary_reason": "",
    "supporting_scores": [],
    "concerns": [],
    "why_not_others": ""
  }
}
```

目的:

- 「なぜこの馬を本命にしたか」
- 「なぜ2番手以下との差をつけたか」
- 「どのスコアを重く見たか」

を保存・検証しやすくする。

### 4.2 LLM予想とルールベース予想の比較

比較したいもの:

- `index_character_agent_v0`
- `llm_character_agent_v0`
- `supervisor_character_agent_v0`

指標:

- 印一致率
- ◎の一致/不一致
- LLMが拾った馬のScore Agent内訳
- quick validation / official validationでの差

## 5. Supervisor Character

### 5.1 統括さんの判断説明

現状:

- `supervisor_character_agent_v0` は各Character Agentのscore/rank/confidenceを統合する。
- 記事ではまだ「どのキャラが支持したか」の説明が薄い。

改善案:

- `components` から以下を記事に出す。

```text
指数の人と条件の人が本命級に評価
血統の人はやや低め
調教の人は相手候補として評価
```

### 5.2 意見割れの扱い

改善案:

- キャラ間で評価が割れた場合は自信度を下げる。
- 本命が複数キャラで一致した場合は自信度を上げる。
- 統括記事では「意見が割れているため見送り寄り」も出せるようにする。

## 6. 買い目

### 6.1 予想根拠と買い目の整合

現状:

- 買い目は印ベースで作成。
- LLMは買い目の理由文だけ整える。

改善案:

- 自信度が低い場合は買い目を少額にする。
- キャラ間で意見が割れる場合は見送り候補にする。
- 前日/当日朝オッズであることを明記する。

### 6.2 オッズ取得範囲拡張

現状:

- 単勝・複勝中心。

将来:

- 馬連
- ワイド
- 三連複

ただしMVPでは無理に広げない。

## 7. WordPress / Article

### 7.1 同一レース複数記事の整理

現状:

- slugを `<race_id>-<agent_id>` にして共存可能。

改善案:

- WordPress側で `article_type`, `character_key`, `agent_id` による表示切替。
- キャラ別記事一覧と統括記事一覧を分ける。

### 7.2 structured_payload_jsonの活用

改善案:

- WordPressテーマ側で `score_breakdown` をカード表示する。
- 文章だけでなく、指数・展開・条件・血統・調教の内訳を表で見せる。

## 8. Validation

### 8.1 Character Agent別Validation

対象:

- `index_character_agent_v0`
- `pace_character_agent_v0`
- `condition_character_agent_v0`
- `pedigree_character_agent_v0`
- `workout_character_agent_v0`
- `llm_character_agent_v0`
- `supervisor_character_agent_v0`

指標:

- ◎勝率 / 複勝率
- 印内3着以内率
- confidence帯別成績
- quick validation
- official validation

### 8.2 記事品質と予想品質を分ける

予想品質:

- 印が当たるか
- confidenceが成績と対応しているか

記事品質:

- 根拠が読者に伝わるか
- 入力データ外の話をしていないか
- キャラらしさがあるか

この2つを混ぜて評価しない。

## 9. 当面の優先順

1. 過去5走Time Index履歴を記事入力に追加
2. Character Agent別の理由生成を改善
3. 統括記事で「どのキャラが支持したか」を明示
4. LLM Character Agentのdecision_factors追加
5. キャラ別記事プロンプト分離
6. WordPressでscore_breakdown表示
7. Character Agent別Validation
