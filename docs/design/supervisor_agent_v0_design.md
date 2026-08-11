# Supervisor Agent v0 Design

最終更新: 2026-07-13

## 1. 目的

`supervisor_agent_v0` は、保存済みの専門家Agent出力を見て総合判断する統括Agentである。

この段階では、専門AgentのFeatureを再計算しない。入力は `agent_scores` に保存済みのスコア・順位・confidence とする。

## 2. 入力

対象専門Agent:

- `index_agent_v0`
- `condition_agent_v0`
- `pace_agent_v0`
- `pedigree_agent_v0`
- `workout_agent_v0`

入力テーブル:

- `agent_scores`
- `prediction_runs`
- `races`
- `entries`
- `results`
- `horses`

## 3. 初期重み

2026年JRA限定の横断Validation結果を踏まえ、v0.1.0 では以下を初期重みとする。

| agent | weight | role |
|---|---:|---|
| `index_agent_v0` | 0.35 | 指数・主軸 |
| `condition_agent_v0` | 0.30 | 条件適性・主軸 |
| `pace_agent_v0` | 0.12 | 展開補助 |
| `pedigree_agent_v0` | 0.12 | 血統補助 |
| `workout_agent_v0` | 0.11 | 調教補助 |

## 4. Score計算

各専門Agentの `normalized_score` を使う。

### v0.1.0

```text
effective_weight = base_weight * specialist_confidence
base_score = sum(normalized_score * effective_weight) / sum(effective_weight)
```

専門Agentが欠損している場合、または confidence が 0.0 の場合は、そのAgentを評価不能として除外する。0点として扱わない。

### v0.1.1

`confidence` の意味を分解する。

- `evidence_confidence`: 材料がどれだけ揃っているか。既存 `agent_scores.confidence` を使う。
- `prediction_confidence`: そのAgentが今回どれだけ強く推しているか。統括側で共通ルールにより計算する。

v0.1.1 では以下を使う。

```text
effective_weight = base_weight * evidence_confidence * prediction_confidence
base_score = sum(normalized_score * effective_weight) / sum(effective_weight)
```

`prediction_confidence` の初期ルール:

- rank 1: base 0.75
- rank 2-3: base 0.60
- rank 4-5: base 0.40
- rank 6以下: base 0.20
- normalized_score >= 80: +0.10
- normalized_score >= 70: +0.05
- normalized_score < 40: -0.05
- score_gap_to_next >= 15: +0.10
- score_gap_to_next >= 8: +0.05
- rank > 1 かつ score_gap_to_prev <= 3: -0.05
- evidence_confidence < 0.3 の場合は最大 0.4

これにより、「材料はあるが横並びで自信がない馬」と「材料もあり、他馬より明確に抜けている馬」を分ける。

上位一致ボーナス:

```text
rank1_count * 2.5
top3_count * 1.0
最大 8.0
```

最終スコア:

```text
supervisor_score = clamp(base_score + agreement_bonus, 0, 100)
```

## 5. confidence

統括confidenceは、材料の揃い具合と専門Agent間の一致度を表す。

```text
coverage_confidence = sum(effective_weight) / total_configured_weight
agreement_confidence = min(0.12, rank1_count * 0.035 + top3_count * 0.015)
supervisor_confidence = clamp(coverage_confidence + agreement_confidence, 0, 1)
```

これは予想的中確率ではなく、統括判断に使える材料の厚さを表す。

## 6. 保存

保存先は既存のPrediction層を使う。

- `prediction_runs`
- `prediction_agents`
- `agent_scores`
- `agent_predictions`

保存値:

- `agent_id = supervisor_agent_v0`
- `score_version = supervisor_prediction_v0.1.1`
- `prediction_version = supervisor_prediction_v0.1.1`
- `feature_version = supervisor_input_v0.1.1`

`agent_predictions.metadata_json` には、各専門Agentのスコア・順位・confidence・入力runを保存する。
v0.1.1 では、componentごとに `evidence_confidence` / `prediction_confidence` / `score_gap_to_next` / `score_gap_to_prev` も保存する。

## 7. 実装CLI

Preview:

```powershell
python E:\keiba-media-platform\scripts\run_supervisor_agent_v0.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2026-01-01 `
  --end-date 2026-07-08 `
  --jra-only
```

Save:

```powershell
python E:\keiba-media-platform\scripts\run_supervisor_agent_v0.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2026-01-01 `
  --end-date 2026-07-08 `
  --jra-only `
  --save
```

Summary:

```powershell
python E:\keiba-media-platform\scripts\summarize_supervisor_agent_v0.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --prediction-run-id <supervisor_prediction_run_id> `
  --start-date 2026-01-01 `
  --end-date 2026-07-08 `
  --jra-only
```

## 8. Out of Scope

この段階では以下を行わない。

- 専門Agentの再計算
- 学習モデル化
- ROI最適化
- 記事生成ロジックの調整
- 買い目生成
- 自動化

## 9. 次の確認

まず 2026年JRA限定で preview / save / summary を確認する。

確認する項目:

- race_count
- runner_count
- unknown_rate
- score分布
- confidence分布
- rank1 / top3 の勝率・複勝率
- mark別件数
- metadata_json に専門Agent入力が入っていること

## 10. v0.1.1 確認結果

対象:

- DB: `E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db`
- 期間: `2026-01-01` 〜 `2026-07-08`
- scope: `jra-only`
- run_id: `supervisor_v0_1_1_20260101_20260708_20260713`

保存結果:

- `agent_scores`: 25,844
- `agent_predictions`: 25,844
- `metadata_json` に `evidence_confidence` / `prediction_confidence` / `score_gap_to_next` / `score_gap_to_prev` を保存

summary:

| metric | v0.1.0 | v0.1.1 |
|---|---:|---:|
| race_count | 1,836 | 1,836 |
| runner_count | 25,844 | 25,844 |
| unknown_rate | 0.03% | 5.44% |
| raw_score_avg | 56.8663 | 67.1744 |
| rank1_win_rate | 17.86% | 17.54% |
| rank1_place_rate | 44.06% | 44.72% |
| rank_top3_win_rate | 14.07% | 13.71% |
| rank_top3_place_rate | 37.47% | 36.26% |

解釈:

- `prediction_confidence` 導入により、低確信の材料は統括scoreへ入りにくくなった。
- rank1の勝率はわずかに下がったが、複勝率は少し上がった。
- unknown扱いは増えたが、これは「低評価」ではなく「統括判断の有効材料が薄い」扱いである。
- v0.1.1 は、統括Agentが専門Agentの自信度を分けて扱う基盤として成立。

残課題:

- score平均が上がっているため、必要ならscoreの再スケーリングを検討する。
- `prediction_confidence` の閾値はまだ初期ルールであり、Agent別に調整余地がある。
- 同一 `agent_id` の複数run比較は、現状の `compare_agent_validation.py` では別名比較できないため、必要なら alias 対応を追加する。
