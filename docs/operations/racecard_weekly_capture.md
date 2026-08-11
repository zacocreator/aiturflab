# 出馬表取得 手動運用手順

## 目的

レース前予想に使う「その時点の出馬表」を、Core DB の最終 `entries / results` とは別に `racecard_snapshots / racecard_entries` として保存する。

`entries / results` は正式結果更新後のCoreデータ、`racecard_*` は予想時点のsnapshotとして扱う。

## 対象データ

- JV-Link dataspec: `RACE`
- JVOpen option: `2`
- 保存先:
  - `racecard_snapshots`
  - `racecard_entries`
  - 必要に応じて `races`
- 保存しないもの:
  - Core `entries`
  - Core `results`

## 検証DBでの実行

本体DBへ入れる前に、まず検証DBで取得確認する。

```powershell
$env:JVLINK_SDK_STRUCT_PATH='E:\shin-keiba\JRA-VAN Data Lab. SDK Ver4.9.0.2\JV-Data構造体\C#版\JVData_Struct.cs'

E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe sync-entries `
  --from 2026-07-11 `
  --to 2026-07-12 `
  --dataspec RACE `
  --option 2 `
  --config E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\appsettings.racecard_update.example.json
```

検証DB:

```text
E:\jravan\jravan_racecard_test.db
```

検証cache:

```text
E:\jravan\cache_racecard_test
```

## 2026-07-11〜2026-07-12 実行結果

実行日時: `2026-07-14 00:03 JST`

JV-Link:

```text
JVOpen dataspec=RACE
fromTime=20260711000000
option=2
savePath=E:\jravan\cache_racecard_test
JVOpen rc=0
ReadCount=23
DownloadCount=22
```

保存結果:

```text
Races=72
Snapshots=72
Entries=946
```

日別確認:

| date | races | snapshots | entry_rows |
|---|---:|---:|---:|
| 2026-07-11 | 36 | 36 | 476 |
| 2026-07-12 | 36 | 108 | 1410 |

`2026-07-12` は過去テスト分のsnapshotが残っているため、snapshot / entry_rows が重複して見える。最新snapshotを使うpreviewでは問題ない。

## Preview確認

```powershell
python E:\keiba-media-platform\scripts\preview_racecards.py `
  --db-path E:\jravan\jravan_racecard_test.db `
  --start-date 2026-07-11 `
  --end-date 2026-07-12 `
  --limit 3 `
  --json
```

確認済み:

- `racecard_entries` が優先利用される
- race単位で出走馬一覧を取得できる
- 枠番、馬番、馬名、騎手、調教師、負担重量を取得できる
- `popularity / win_odds` は出馬表だけでは入らない

## 本体DBへ入れる場合

本体DB:

```text
E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db
```

本体DBで実行する場合は、事前にバックアップを作る。

```powershell
Copy-Item `
  E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  E:\jravan\jravan_mvp_2016_2026_07_08_before_racecard_capture_YYYYMMDD.db
```

取得コマンド:

```powershell
$env:JVLINK_SDK_STRUCT_PATH='E:\shin-keiba\JRA-VAN Data Lab. SDK Ver4.9.0.2\JV-Data構造体\C#版\JVData_Struct.cs'

E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe sync-entries `
  --from YYYY-MM-DD `
  --to YYYY-MM-DD `
  --dataspec RACE `
  --option 2 `
  --config E:\keiba-media-platform\config\local.main_snapshot.json
```

## オッズ取得との関係

出馬表取得だけでは `popularity / win_odds` は入らない。

オッズを使う場合は、対象 `race_id` に対して `sync-odds` を別途実行する。

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe sync-odds `
  --race-id 2026071102010901 `
  --dataspec 0B30 `
  --config E:\keiba-media-platform\config\local.main_snapshot.json
```

保存先:

```text
odds_snapshots
```

## 買い目案の生成

記事に買い目案を入れる場合は、予想run保存後に `bet_suggestions` を作成する。

MVPでは、直前オッズ前提の期待値最適化ではなく、保存済みの印から少点数の買い目案を作る。

```powershell
python E:\keiba-media-platform\scripts\run_bet_suggestion_v0.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --prediction-run-id <prediction_run_id> `
  --race-id <race_id> `
  --agent-id index_character_agent_v0 `
  --save
```

生成対象:

- ワイド
- 馬連
- 三連複

注意:

- 買い目案は `bet_suggestions` に保存する。
- 記事公開時点では前日オッズまたは当日朝オッズになる可能性がある。
- 直前オッズとは異なる可能性があるため、記事では「参考オッズ」として扱う。
- `odds_snapshots` に該当券種・組み合わせがない場合は、オッズ未取得の買い目案として保存する。
- 現時点では買い目Validationと購入金額配分は未実装。

## 運用上の注意

- `RACE option=2` はレース前・直近更新用として使う。
- 先週分の再取得は今回確認できたが、通常運用ではレース前に取得してsnapshotを固定する。
- 取消・除外情報は `JG` として読めているが、`racecard_entries.entry_status` への反映はまだMVP扱い。
- 同じraceを複数回取得するとsnapshotが増える。previewは最新snapshotを使う。
- 出馬表snapshotは予想用、Core `entries / results` は正式結果用として責務を分ける。

## 次回の自然な流れ

1. 次週の出馬表配信後、検証DBで `sync-entries` を実行する。
2. 問題なければ本体DBをバックアップする。
3. 本体DBへ `sync-entries` を実行する。
4. 必要なrace_idに対して `sync-odds` を実行する。
5. `preview_racecard_specialist_agents.py` で各Agentの出馬表ベース予想を確認する。

## 出馬表ベース正式予想runの保存

出馬表snapshotを入力にした週次の正式予想は、`run_racecard_prediction_save.py` で保存する。

このrunは、結果入りCore DBを直接予想対象にするのではなく、`racecard_entries` の最新snapshotを入力にする。

保存先:

```text
prediction_runs
agent_scores
agent_predictions
```

1レース単位:

```powershell
python E:\keiba-media-platform\scripts\run_racecard_prediction_save.py `
  --racecard-db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --feature-db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --race-id <race_id> `
  --prediction-run-id racecard_prediction_<yyyymmdd>_<race_id>
```

日付範囲:

```powershell
python E:\keiba-media-platform\scripts\run_racecard_prediction_save.py `
  --racecard-db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --feature-db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date YYYY-MM-DD `
  --end-date YYYY-MM-DD
```

保存されるAgent:

- `index_agent_v0`
- `pace_agent_v0`
- `condition_agent_v0`
- `pedigree_agent_v0`
- `workout_agent_v0`

同一 `prediction_run_id` に複数Agentの `agent_scores / agent_predictions` を保存する。
`quick validation` では `--agent-id` を指定して、どのAgentの予想を振り返るかを明示する。

## 出馬表runから速報Validationまでの確認例

予想記事preview:

```powershell
python E:\keiba-media-platform\scripts\generate_article_preview.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --prediction-run-id <racecard_prediction_run_id> `
  --race-id <race_id> `
  --agent-id index_agent_v0
```

速報結果取得:

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe sync-quick-results `
  --race-id <race_id> `
  --dataspec 0B12 `
  --config E:\keiba-media-platform\config\local.main_snapshot.json
```

速報Validation:

```powershell
python E:\keiba-media-platform\scripts\run_quick_validation_save.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --prediction-run-id <racecard_prediction_run_id> `
  --race-id <race_id> `
  --agent-id index_agent_v0
```

速報振り返り記事preview:

```powershell
python E:\keiba-media-platform\scripts\generate_quick_review_article_preview.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --quick-validation-run-id <quick_validation_run_id>
```

速報振り返り記事保存:

```powershell
python E:\keiba-media-platform\scripts\run_quick_review_article_save.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --quick-validation-run-id <quick_validation_run_id>
```

## 2026-07-11 五稜郭ステークス 通し確認

検証対象:

```text
race_id: 2026071102010911
race: 2026-07-11 Hakodate 11R 五稜郭ステークス
```

出馬表ベース正式予想run:

```text
prediction_run_id: racecard_prediction_flow_test_2026071102010911_20260714
prediction_version: racecard_prediction_v0.1.0
run_mode: racecard_formal_prediction
agent_scores_count: 65
agent_predictions_count: 65
```

Agent別保存件数:

| agent_id | rows |
|---|---:|
| index_agent_v0 | 13 |
| pace_agent_v0 | 13 |
| condition_agent_v0 | 13 |
| pedigree_agent_v0 | 13 |
| workout_agent_v0 | 13 |

速報Validation:

```text
quick_validation_run_id: quick_validation_racecard_flow_test_2026071102010911_20260714
agent_id: index_agent_v0
top_pick_finish_position: 7
top_pick_win: 0
top_pick_place: 0
marked_horses_in_top3: 2
winner_mark: △
```

速報振り返り記事:

```text
article_generation_run_id: quick_review_article_v0_1_0_2026071102010911_20260713154218
status: draft
```
