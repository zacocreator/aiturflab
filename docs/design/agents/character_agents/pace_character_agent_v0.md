# Pace Character Agent v0 Design

## 1. 目的

`pace_character_agent_v0` は、展開・ペースを重視する予想キャラクターAgentである。

`pace_agent_v0` の展開スコアを主軸にしつつ、指数・条件・血統・調教の専門スコアも補助的に参照して、展開担当キャラクターとして予想印を作る。

## 2. Agent基本情報

| 項目 | 値 |
|---|---|
| agent_id | `pace_character_agent_v0` |
| agent_layer | `character_prediction` |
| character_key | `pace_character` |
| character_name | `展開担当（仮）` |
| primary_axis | `pace` |
| score_version | `pace_character_score_v0.1.0` |
| prediction_version | `pace_character_prediction_v0.1.0` |
| feature_version | `character_input_v0.1.0` |
| run_mode | `character_prediction` |

## 3. キャラクター仮設定

| 項目 | 内容 |
|---|---|
| 得意分野 | 想定ペース、脚質、展開利 |
| 苦手分野 | 新馬戦、脚質材料が薄いレース、極端な不確実性 |
| 予想スタイル | 展開が向きそうな馬を中心に、指数で能力下限を確認する |
| 穴馬の拾い方 | 展開利があり、指数・条件が最低限足りる人気薄を拾う |
| 慎重になる条件 | pace confidenceが低い、脚質材料が薄い、展開が読みづらい |
| 記事での役割 | 「レースの流れから浮上する馬」を説明する専門家 |
| 口調 | レース展開を読む語り口。根拠が薄い場合は断定しない |

## 4. 入力Score

必須入力:

- `pace_agent_v0`

補助入力:

- `index_agent_v0`
- `condition_agent_v0`
- `pedigree_agent_v0`
- `workout_agent_v0`

## 5. 初期Weight

```text
pace:      0.55
index:     0.25
condition: 0.10
pedigree:  0.05
workout:   0.05
```

意図:

- `pace` は主軸。
- `index` は展開利だけで能力不足の馬を持ち上げすぎないために使う。
- `condition` はコース・距離の展開適性確認に使う。
- `pedigree` / `workout` は補助材料に留める。

## 6. character_score 算出方針

各Score Agentの `normalized_score` を重み付きで合成する。

unknown は0点ではなく `50.0` として扱う。

軽い補正候補:

- pace confidenceが低い場合はconfidenceを下げる
- index rankが極端に低い場合は軽く減点
- condition rankが極端に低い場合は軽く減点

## 7. 印ルール

基本は共通Character Agentルールに従う。

`▲` や `☆` は展開利が明確で、かつindexが大きく崩れていない馬を優先する。

## 8. Article素材

保存したい素材:

- 想定ペース
- 展開利の理由
- 脚質面の評価
- 展開が読みにくい場合の注意

## 9. Validation観点

- pace rank上位馬の成績
- ◎ / ○ / ▲ の勝率・複勝率
- 展開利候補の複勝率
- confidence帯別成績
- `pace_agent_v0` 単独との比較

## 10. MVPでやらないこと

- レース映像由来の脚質判定
- 騎手の戦術傾向
- 詳細な隊列シミュレーション
- LLMによる展開再判断
