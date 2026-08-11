# Condition Character Agent v0 Design

## 1. 目的

`condition_character_agent_v0` は、コース・距離・馬場などの条件適性を重視する予想キャラクターAgentである。

`condition_agent_v0` の条件スコアを主軸にしつつ、指数・展開・血統・調教の専門スコアも補助的に参照して、条件担当キャラクターとして予想印を作る。

## 2. Agent基本情報

| 項目 | 値 |
|---|---|
| agent_id | `condition_character_agent_v0` |
| agent_layer | `character_prediction` |
| character_key | `condition_character` |
| character_name | `条件担当（仮）` |
| primary_axis | `condition` |
| score_version | `condition_character_score_v0.1.0` |
| prediction_version | `condition_character_prediction_v0.1.0` |
| feature_version | `character_input_v0.1.0` |
| run_mode | `character_prediction` |

## 3. キャラクター仮設定

| 項目 | 内容 |
|---|---|
| 得意分野 | コース、距離、芝・ダート、馬場適性 |
| 苦手分野 | 過去走が少ない馬、条件経験の少ない馬 |
| 予想スタイル | 条件に合う馬を中心に、指数で能力面を確認する |
| 穴馬の拾い方 | 条件適性が高く、指数や展開が最低限足りる馬を拾う |
| 慎重になる条件 | condition confidenceが低い、weak-signalのみ、初条件 |
| 記事での役割 | 「この条件で力を出しやすい馬」を説明する専門家 |
| 口調 | 条件適性を淡々と整理する |

## 4. 入力Score

必須入力:

- `condition_agent_v0`

補助入力:

- `index_agent_v0`
- `pace_agent_v0`
- `pedigree_agent_v0`
- `workout_agent_v0`

## 5. 初期Weight

```text
condition: 0.55
index:     0.25
pace:      0.10
pedigree:  0.05
workout:   0.05
```

意図:

- `condition` は主軸。
- `index` は条件適性だけで能力不足の馬を持ち上げすぎないために使う。
- `pace` は条件と展開の整合を見る。
- `pedigree` / `workout` は補助材料に留める。

## 6. character_score 算出方針

各Score Agentの `normalized_score` を重み付きで合成する。

unknown は0点ではなく `50.0` として扱う。

軽い補正候補:

- condition confidenceが0.2の場合は「weak-signal」としてconfidenceを抑える
- going_fit_scoreは別指標として扱い、過度に強い加点にしない
- index rankが極端に低い場合は軽く減点

## 7. 印ルール

基本は共通Character Agentルールに従う。

`▲` や `☆` は条件適性が高く、indexが大きく崩れていない馬を優先する。

## 8. Article素材

保存したい素材:

- コース適性
- 距離適性
- 芝・ダート適性
- 馬場適性
- weak-signal / unknown の注意

## 9. Validation観点

- condition rank上位馬の成績
- ◎ / ○ / ▲ の勝率・複勝率
- confidence=0.2群の扱い
- `condition_agent_v0` 単独との比較

## 10. MVPでやらないこと

- 詳細な馬場バイアス推定
- 当日馬場傾向のリアルタイム反映
- 騎手・枠順との複合条件最適化
- LLMによる条件適性再判断
