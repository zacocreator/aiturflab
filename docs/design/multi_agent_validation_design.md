# Multi-Agent Validation Design

最終更新: 2026-07-13

## 1. 目的

複数の専門家Agentを同じレース集合で比較し、統括Predictionへ進む前に各Agentの得意・不得意を観察できるようにする。

この段階では、Agentのスコアを統合しない。まず保存済み `agent_scores` を横断集計し、以下を確認する。

- Agent別 coverage / unknown rate
- rank1 / rank top3 の勝率・複勝率・ROI
- confidence 帯別成績
- 人気帯別の傾向
- 芝/ダート別の傾向
- Agent同士の上位馬一致率

## 2. 対象Agent

初期対象は以下。

- `index_agent_v0`
- `pace_agent_v0`
- `condition_agent_v0`
- `pedigree_agent_v0`
- `workout_agent_v0`

各Agentは同じ `agent_scores` に保存される。比較CLIでは、`agent_id` と `prediction_run_id` の組み合わせを比較単位とする。

## 3. 入力

主入力:

- `agent_scores`
- `prediction_runs`
- `races`
- `entries`
- `results`
- `payouts`

任意条件:

- `start-date`
- `end-date`
- `jra-only`
- `agent-run`
- `agent`

## 4. 出力指標

Agent別に出す指標:

- `race_count`
- `runner_count`
- `scored_count`
- `unknown_count`
- `unknown_rate`
- `raw_score_distribution`
- `normalized_score_distribution`
- `confidence_distribution`
- `rank_1`
- `rank_top3`
- `unknown_group`
- `confidence_band_results`
- `popularity_band_rank1`
- `surface_results_rank1`

Agent間比較:

- common race count
- rank1 same rate
- top3 average overlap count
- top3 overlap rate

## 5. jra-only を主軸にする理由

Workout / Condition / Pedigree / Pace は地方・対象外を含めると coverage 差が大きくなる。

そのため、Agent性能の比較・調整は `jra-only` を主軸にする。all summary は coverage 監視用として扱う。

## 6. 実装

追加CLI:

```text
scripts/compare_agent_validation.py
```

例:

```powershell
python E:\keiba-media-platform\scripts\compare_agent_validation.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2026-01-01 `
  --end-date 2026-07-08 `
  --jra-only
```

デフォルトでは、latest run 自動選択時に `--min-race-count 100` を適用する。これは記事確認用の smoke run を誤って拾わないためである。

明示的にrunを指定する場合:

```powershell
python E:\keiba-media-platform\scripts\compare_agent_validation.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2026-01-01 `
  --end-date 2026-07-08 `
  --jra-only `
  --agent-run index_agent_v0=<prediction_run_id> `
  --agent-run pace_agent_v0=<prediction_run_id> `
  --agent-run condition_agent_v0=<prediction_run_id> `
  --agent-run pedigree_agent_v0=<prediction_run_id> `
  --agent-run workout_agent_v0=<prediction_run_id>
```

JSON出力:

```powershell
python E:\keiba-media-platform\scripts\compare_agent_validation.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2026-01-01 `
  --end-date 2026-07-08 `
  --jra-only `
  --json
```

## 7. 現時点の位置づけ

このCLIは保存済みデータを読むだけで、新しいValidationテーブルには保存しない。

理由:

- まず比較観察を軽く回せることを優先する
- 指標が固まる前にテーブルを増やしすぎない
- 統括Predictionの設計前に、どの比較軸が有効か確認する

将来的に指標が固まったら、`validation_summary_stats` 相当の保存テーブルへ移す。

## 8. Out of Scope

この段階では以下を行わない。

- Agentスコアの統合
- 統括Predictionの実装
- Article生成
- ROI最適化
- validation summary のDB保存
- 自動化

## 9. 次の判断

横断集計の結果を見て、次を判断する。

- どのAgentを統括Predictionの主材料にするか
- どのAgentを補助材料に留めるか
- confidence が低いAgent出力をどう扱うか
- Agent間で上位馬が一致した場合に加点するか
- Agent間で意見が割れた場合に記事素材として使うか
