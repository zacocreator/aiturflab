# Supervisor Character Agent v0 Design

## 1. 目的

`supervisor_character_agent_v0` は、各Character Agentの予想を見たうえで総合判断する統括キャラクターAgentである。

既存の `supervisor_agent_v0` はScore Agentを直接統合しているが、本線では Character Agent の予想を統合する。つまり、指数の人・血統の人・展開の人・条件の人・調教の人の意見を見て、統括さんとして最終印を作る。

## 2. Agent基本情報

| 項目 | 値 |
|---|---|
| agent_id | `supervisor_character_agent_v0` |
| agent_layer | `supervisor_character_prediction` |
| character_key | `supervisor_character` |
| character_name | `統括担当（仮）` |
| primary_axis | `multi_character_consensus` |
| score_version | `supervisor_character_score_v0.1.0` |
| prediction_version | `supervisor_character_prediction_v0.1.0` |
| feature_version | `supervisor_character_input_v0.1.0` |
| run_mode | `supervisor_character_prediction` |

## 3. キャラクター仮設定

| 項目 | 内容 |
|---|---|
| 得意分野 | 複数キャラクター予想の比較、総合判断 |
| 苦手分野 | 全キャラクターの材料が薄いレース |
| 予想スタイル | キャラクター間の一致・対立を見て、最終印を決める |
| 穴馬の拾い方 | 複数キャラが拾っている、または特定キャラの根拠が強い馬を拾う |
| 慎重になる条件 | キャラ間で評価が割れる、confidenceが低い、出馬表情報が薄い |
| 記事での役割 | 「各専門家の見解を踏まえた総合予想」を説明する |
| 口調 | まとめ役。断定しすぎず、判断理由を整理する |

## 4. 入力

主入力:

- `index_character_agent_v0`
- `pace_character_agent_v0`
- `condition_character_agent_v0`
- `pedigree_character_agent_v0`
- `workout_character_agent_v0`

補助入力:

- 必要に応じてScore Agentの生スコアをmetadata確認用に参照する

## 5. 初期Weight

MVP初期weightは、Character Agentの実装が揃ってから確定する。

初期案:

```text
index_character:     0.35
pace_character:      0.20
condition_character: 0.20
pedigree_character:  0.15
workout_character:   0.10
```

意図:

- 指数キャラは能力面の基準として厚めに見る。
- 展開・条件キャラはレースごとの実戦条件を補正する。
- 血統・調教キャラは補助材料として扱う。

## 6. supervisor_score 算出方針

各Character Agentの `character_score` / `normalized_score` を重み付きで合成する。

加点候補:

- 複数キャラでrank1
- 複数キャラでtop3
- キャラ間の評価一致

減点候補:

- 主軸キャラ間で大きく評価が割れる
- confidenceが全体的に低い
- 主要キャラの材料がunknown

unknown は低評価ではなく評価不能として扱う。

## 7. 印ルール

基本は共通の印意味に従う。

```text
◎: 統括視点の本命
○: 相手筆頭
▲: 複数キャラまたは強い専門根拠で拾う馬
△: 押さえ
☆: 注目・穴候補
```

## 8. Article素材

保存したい素材:

- どのキャラが支持したか
- キャラ間の一致
- キャラ間の意見割れ
- 本命にした理由
- 最大の不安要素

統括記事では、各キャラの意見をそのまま並べるだけでなく、最終判断として整理する。

## 9. Validation観点

- ◎ 勝率 / 複勝率
- 印内3着以内率
- 各Character Agent単独との比較
- キャラ一致数別成績
- confidence帯別成績
- quick validation / official validationの両方

## 10. MVPでやらないこと

- LLMに最終判断を委ねる
- 機械学習でweight最適化
- ROI最適化
- 買い目の高度最適化
- キャラクター口調の最終調整
