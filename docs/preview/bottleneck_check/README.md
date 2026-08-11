# Prediction Bottleneck Check 2026-07-25

## Scope

対象DB:

```text
E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db
```

主対象レース:

```text
2026072507020108
2026-07-25 中京 8R 香嵐渓特別
8頭立て
```

比較用レース:

```text
2026072504020107
2026-07-25 新潟 7R 新潟日報賞
18頭立て
```

## Generated Artifacts

### Score Agent

```text
docs\preview\bottleneck_check\01_score_2026072507020108.json
```

Run:

```text
bottleneck_score_2026072507020108_20260725
```

結果:

- `race_count`: 1
- `error_count`: 0
- `agent_scores_count`: 40
- `agent_predictions_count`: 40
- 5 Agent x 8頭ぶん保存済み

### LLM Character Agent

```text
docs\preview\bottleneck_check\02_llm_character_2026072507020108.json
docs\preview\bottleneck_check\02_llm_character_console_2026072507020108.json
```

Run:

```text
bottleneck_index_llm_2026072507020108_20260725
```

結果:

- `agent_id`: `index_llm_character_agent_v0`
- `source_prediction_run_id`: `bottleneck_score_2026072507020108_20260725`
- `validation_warnings`: なし
- `prediction_count`: 6
- 印:
  - ◎ 7 サイモンシャリオ
  - ○ 2 サラコスティ
  - ▲ 3 サンダーバード
  - △ 5 ブラックシャリマー
  - △ 8 ロードフィレール
  - ☆ 1 スノースケープ

### Structured Article

```text
docs\preview\bottleneck_check\2026072507020108_index_llm_character_agent_v0_structured_article.json
docs\preview\bottleneck_check\2026072507020108_index_llm_character_agent_v0_structured_article.md
docs\preview\bottleneck_check\03_article_console_2026072507020108.json
```

結果:

- `predictor_name`: 野原 しすう
- `confidence.score`: 86
- `is_pass`: false
- `total_bet_amount`: 10000
- 買い目:
  - 単勝 7
  - 複勝 7
  - ワイド 7-2
  - 馬連 7-2
  - 三連複 7-2-3

## Timing

### End-to-end small race

| Step | Race | Elapsed |
| --- | --- | ---: |
| Score Agent save | 2026072507020108 | 18.125 sec |
| LLM Character save | 2026072507020108 | 72.650 sec |
| Structured Article build | 2026072507020108 | 0.337 sec |

### Score Agent timing detail

8頭立て:

```text
docs\preview\bottleneck_check\04_score_agent_timing_2026072507020108.json
```

| Step | Elapsed |
| --- | ---: |
| load_racecard_targets | 0.002 sec |
| index_agent_v0 | 0.008 sec |
| condition_agent_v0 | 0.177 sec |
| pace_agent_v0 | 0.180 sec |
| pedigree_agent_v0 | 8.210 sec |
| workout_agent_v0 | 0.003 sec |

18頭立て:

```text
docs\preview\bottleneck_check\05_score_agent_timing_2026072504020107.json
```

| Step | Elapsed |
| --- | ---: |
| load_racecard_targets | 0.007 sec |
| index_agent_v0 | 0.221 sec |
| condition_agent_v0 | 0.200 sec |
| pace_agent_v0 | 0.295 sec |
| pedigree_agent_v0 | 10.496 sec |
| workout_agent_v0 | 0.048 sec |

## Bottleneck Findings

### 1. LLM Character Agent is the largest wall-clock bottleneck

8頭立てでも `run_llm_character_agent_v0.py --save` に約73秒かかった。

主因候補:

- `gemma4:31b-cloud` の生成時間
- 1レースごとに Ollama API を同期実行している
- 入力 JSON に5専門Agentぶんの全馬スコアを渡している

記事生成自体は0.3秒台なので、記事層は時間ボトルネックではない。

### 2. Score Agent layerでは pedigree_agent_v0 が突出して重い

8頭立てで約8.2秒、18頭立てで約10.5秒。

`condition_agent_v0` / `pace_agent_v0` / `index_agent_v0` / `workout_agent_v0` は概ね0.3秒未満だった。

### 3. pedigree_agent_v0 のSQLが広くスキャンしている

query plan では `results` を広くスキャンしてから `races` / `horses` / `pedigree_ancestors` を引いている。

確認された plan の要点:

```text
SCAN rs USING INDEX sqlite_autoindex_results_1
SEARCH r USING INDEX sqlite_autoindex_races_1 (race_id=?)
SEARCH h USING INDEX sqlite_autoindex_horses_1 (horse_id=?)
USE TEMP B-TREE FOR ORDER BY
```

対象レースの父・母父名に対する過去走一致行は 46,836 行だった。

### 4. 血統名の持ち方にズレがある

対象馬の `horses.sire_name` / `horses.damsire_name` は null で、`pedigree_ancestors` から父・母父名を補完していた。

一方、過去走検索側は `h.sire_name IN (...) OR h.damsire_name IN (...)` を WHERE に使っている。データの埋まり方によっては、血統検索の網羅性と性能の両方に影響する。

### 5. workout_agent_v0 は品質面の弱点候補

中京8Rでは8頭中3頭が rank 不明、平均 confidence は 0.288。

時間は軽いが、予想材料としては欠損が残っている。

## Human-readable Review Summary

```text
予想生成後
- Score Agent run: bottleneck_score_2026072507020108_20260725
- 5 Agent x 8頭 = 40 scores / 40 predictions 保存
- エラーなし
- 弱点: workout は3頭 rank 不明、pedigree は処理が重い

記事生成依頼時
- DB: E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db
- prediction_run_id: bottleneck_index_llm_2026072507020108_20260725
- source_prediction_run_id: bottleneck_score_2026072507020108_20260725
- race_id: 2026072507020108
- agent_id: index_llm_character_agent_v0
- output: docs\preview\bottleneck_check

記事生成後
- JSON: docs\preview\bottleneck_check\2026072507020108_index_llm_character_agent_v0_structured_article.json
- Markdown: docs\preview\bottleneck_check\2026072507020108_index_llm_character_agent_v0_structured_article.md
- 本命: 7 サイモンシャリオ
- 相手: 2 サラコスティ, 3 サンダーバード
- 買い目合計: 10,000円
- is_pass: false
- 自信度: 86 / 100
```

## Next Actions

1. LLM処理の短縮:
   - 小さいモデルで同一raceを比較する
   - prompt/input JSON を削る
   - 複数レースを非同期または並列実行する

2. 血統処理の短縮:
   - `horses(sire_name)` / `horses(damsire_name)` のインデックスを検討する
   - `results(horse_id)` / `races(date)` の検索補助インデックスを検討する
   - `pedigree_ancestors(ancestor_index, ancestor_name, horse_id)` のインデックスを検討する
   - 予想時に都度過去走検索するのではなく、保存済み `runner_feature_pedigree` を優先利用する設計に寄せる

3. 調教欠損:
   - `runner_feature_workout` の coverage をrace単位で見える化する
   - 欠損が多い race は記事内で調教材料の信頼度を下げる
