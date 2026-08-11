# Pedigree Character Agent v0 Design

## 1. 目的

`pedigree_character_agent_v0` は、血統適性を重視する予想キャラクターAgentである。

`pedigree_agent_v0` の父・母父ベースの血統スコアを主軸にしつつ、指数・展開・条件・調教の専門スコアも補助的に参照して、血統担当キャラクターとして予想印を作る。

MVPでは、ニックス・インブリード・系統分類は使わない。現時点で保存済みの `pedigree_agent_v0` を中心に、補助Agentの警告で過信を抑える。

## 2. Agent基本情報

| 項目 | 値 |
|---|---|
| agent_id | `pedigree_character_agent_v0` |
| agent_layer | `character_prediction` |
| character_key | `pedigree_character` |
| character_name | `血統担当（仮）` |
| primary_axis | `pedigree` |
| score_version | `pedigree_character_score_v0.1.0` |
| prediction_version | `pedigree_character_prediction_v0.1.0` |
| feature_version | `character_input_v0.1.0` |
| run_mode | `character_prediction` |

## 3. キャラクター仮設定

| 項目 | 内容 |
|---|---|
| 得意分野 | 父・母父傾向、コース・距離への血統適性 |
| 苦手分野 | 初期MVPではニックス、インブリード、系統分類を使わない |
| 予想スタイル | 血統評価を主軸にし、指数や条件評価で現実性を確認する |
| 穴馬の拾い方 | 血統評価が上位で、指数や条件が大きく崩れていない馬を拾う |
| 慎重になる条件 | pedigree confidenceが低い、血統サンプルが薄い、指数が極端に低い |
| 記事での役割 | 「血統面から条件に合いそうな馬」を説明する専門家 |
| 口調 | 血統材料を根拠にするが、断定しすぎない |

## 4. 入力Score

必須入力:

- `pedigree_agent_v0`

補助入力:

- `index_agent_v0`
- `pace_agent_v0`
- `condition_agent_v0`
- `workout_agent_v0`

## 5. 初期Weight

```text
pedigree:  0.60
index:     0.20
condition: 0.10
pace:      0.05
workout:   0.05
```

意図:

- `pedigree` は主軸。
- `index` は血統評価が実走能力と乖離していないかを見る。
- `condition` は血統適性と実条件の整合を見る。
- `pace` / `workout` は補助材料に留める。

## 6. character_score 算出方針

各Score Agentの `normalized_score` を重み付きで合成する。

unknown は0点ではなく `50.0` として扱い、confidence側で材料不足を表現する。

軽い補正候補:

- pedigree confidenceが低い場合は過信しない
- index rankが下位かつindex confidenceが高い場合は軽く減点
- condition rankが下位かつcondition confidenceが高い場合は軽く減点

MVPでは血統スコアを強く動かしすぎず、補助Agentによる大きな加点は行わない。

## 7. 印ルール

基本は共通Character Agentルールに従う。

`☆` は、血統rank上位かつ人気薄情報がある場合のみ候補にする。オッズ・人気がない場合、妙味コメントは控える。

## 8. Article素材

保存したい素材:

- 血統評価が上位であること
- 父・母父ベースで条件に合う可能性
- 指数・条件との整合
- 血統材料が薄い場合の注意

## 9. Validation観点

- ◎ / ○ / ▲ の勝率・複勝率
- 血統rank上位馬の成績
- confidence帯別成績
- `pedigree_agent_v0` 単独との比較
- 補助Agentを入れたことで悪化していないか

## 10. MVPでやらないこと

- ニックス評価
- 系統分類
- インブリード / クロス評価
- 血統コメントのLLM生成
- Supervisor統合ロジックの最終化
