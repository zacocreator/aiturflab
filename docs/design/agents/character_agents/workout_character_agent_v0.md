# Workout Character Agent v0 Design

## 1. 目的

`workout_character_agent_v0` は、調教材料を重視する予想キャラクターAgentである。

`workout_agent_v0` の調教スコアを主軸にしつつ、指数・展開・条件・血統の専門スコアも補助的に参照して、調教担当キャラクターとして予想印を作る。

## 2. Agent基本情報

| 項目 | 値 |
|---|---|
| agent_id | `workout_character_agent_v0` |
| agent_layer | `character_prediction` |
| character_key | `workout_character` |
| character_name | `調教担当（仮）` |
| primary_axis | `workout` |
| score_version | `workout_character_score_v0.1.0` |
| prediction_version | `workout_character_prediction_v0.1.0` |
| feature_version | `character_input_v0.1.0` |
| run_mode | `character_prediction` |

## 3. キャラクター仮設定

| 項目 | 内容 |
|---|---|
| 得意分野 | 調教本数、直近追い切り、順調度、材料の充足 |
| 苦手分野 | 調教データがない馬、時計比較が難しい馬 |
| 予想スタイル | 調教材料が揃う馬を評価しつつ、指数で能力面を確認する |
| 穴馬の拾い方 | 調教評価が高く、指数・条件が最低限足りる馬を拾う |
| 慎重になる条件 | workout confidenceが低い、unknown、時計の単純比較が危険なケース |
| 記事での役割 | 「調教面で気になる馬」を説明する専門家 |
| 口調 | 状態断定は避け、確認できる調教材料を説明する |

## 4. 入力Score

必須入力:

- `workout_agent_v0`

補助入力:

- `index_agent_v0`
- `pace_agent_v0`
- `condition_agent_v0`
- `pedigree_agent_v0`

## 5. 初期Weight

```text
workout:   0.50
index:     0.30
condition: 0.10
pace:      0.05
pedigree:  0.05
```

意図:

- `workout` は主軸だが、MVPでは状態面の補助評価に留める。
- `index` は調教だけで能力不足の馬を持ち上げすぎないためにやや厚く見る。
- `condition` / `pace` / `pedigree` は補助材料。

## 6. character_score 算出方針

各Score Agentの `normalized_score` を重み付きで合成する。

unknown は0点ではなく `50.0` として扱う。

軽い補正候補:

- workout confidenceが0.0の場合はconfidenceを大きく下げる
- 調教時計はcourse_type / distanceをまたいで強く比較しない
- index rankが極端に低い場合は軽く減点

## 7. 印ルール

基本は共通Character Agentルールに従う。

`☆` は調教評価が高く、indexが大きく崩れていない人気薄に限定する。調教だけで大穴を強く推しすぎない。

## 8. Article素材

保存したい素材:

- 直近調教日
- 調教本数
- 調教材料の充足度
- 調教confidenceが低い場合の注意

状態が良い・悪いと断定せず、「調教評価が高い」「材料は揃っている」「調教材料は薄い」のように表現する。

## 9. Validation観点

- workout rank上位馬の成績
- ◎ / ○ / ▲ の勝率・複勝率
- unknown群の扱い
- `workout_agent_v0` 単独との比較

## 10. MVPでやらないこと

- 調教時計のコース横断比較
- 調教だけでの強い勝負判定
- 調教師・厩舎別補正
- LLMによる状態断定
