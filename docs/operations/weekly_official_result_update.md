# 週次正式結果更新手順

最終更新: 2026-07-13

## 目的

この手順は、JRA-VAN の正式データ更新後に、ローカルの本体 SQLite DB へ正式なレース結果を反映し、保存済み予想を正式結果ベースで検証するための運用手順です。

速報結果フローとは役割を分けます。

- 速報結果: レース直後の確認用。`0B12` を取得し、`quick_result_*` / `quick_validation_*` に保存する。
- 正式結果: 翌週以降の正式更新用。通常の `RACE` 更新で Core DB の `results` / `payouts` / `races` / `entries` を更新する。

正式結果更新後の Core DB が、Feature 再生成、Prediction 検証、Article 振り返り、将来の学習用データの基準になります。

## 対象DB

本体DB:

```text
E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db
```

設定ファイル:

```text
E:\keiba-media-platform\config\local.main_snapshot.json
```

C# batch:

```text
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe
```

## 事前確認

1. JRA-VAN 側で正式結果が配信済みであることを確認する。
2. JV-Link のメンテナンス時間中ではないことを確認する。
3. 本体DBを直接更新するため、必ずバックアップを作成する。
4. 速報用の `sync-quick-results` ではなく、正式更新用の `RACE` 更新を使う。
5. 出馬表用の `sync-entries` は正式結果更新には使わない。

SDK構造体パスを設定します。

```powershell
$env:JVLINK_SDK_STRUCT_PATH='E:\shin-keiba\JRA-VAN Data Lab. SDK Ver4.9.0.2\JV-Data構造体\C#版\JVData_Struct.cs'
```

## 1. バックアップ

更新前に本体DBをコピーします。ファイル名には更新日を入れます。

```powershell
Copy-Item `
  -LiteralPath E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  -Destination E:\jravan\jravan_mvp_2016_2026_07_08_before_official_result_update_YYYYMMDD.db
```

## 2. 更新前サマリ確認

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe db-summary `
  --config E:\keiba-media-platform\config\local.main_snapshot.json
```

確認する主なテーブル:

- `races`
- `entries`
- `results`
- `payouts`
- `checkpoints`
- `quick_result_snapshots`
- `quick_validation_runs`

## 3. 正式結果の通常更新

まずは通常の差分更新を使います。週次運用ではこれを基本にします。

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe sync `
  --mode incremental `
  --dataspec RACE `
  --option 1 `
  --config E:\keiba-media-platform\config\local.main_snapshot.json
```

想定:

- Core DB の `races` / `entries` / `results` / `payouts` が更新される。
- `checkpoints` が更新される。
- 既存の `quick_result_*` は更新しない。

## 4. 期間指定での補修更新

差分更新後に対象週の結果が足りない場合だけ、期間指定で補修します。

例: 2026-07-04 から 2026-07-12 までを補修する場合。

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe sync-range `
  --from 2026-07-04 `
  --to 2026-07-12 `
  --chunk-days 31 `
  --dataspec RACE `
  --option 3 `
  --config E:\keiba-media-platform\config\local.main_snapshot.json
```

注意:

- `sync-range` の `option=3` は過去・期間指定の補修向けです。
- JV-Link 側のダイアログが出る可能性があります。
- 毎週の通常運用では、まず `sync --mode incremental --option 1` を優先します。

## 5. DIFN更新の判断

正式結果更新後、`entries` / `results` に出てくる `horse_id` が `horses` に存在しない場合だけ、DIFN の更新を検討します。

まず、欠損があるかを確認します。

```powershell
@'
import sqlite3

db = r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db"
conn = sqlite3.connect(db)
missing = conn.execute("""
SELECT COUNT(DISTINCT x.horse_id)
FROM (
  SELECT horse_id FROM entries WHERE horse_id IS NOT NULL
  UNION
  SELECT horse_id FROM results WHERE horse_id IS NOT NULL
) x
LEFT JOIN horses h ON h.horse_id = x.horse_id
WHERE h.horse_id IS NULL
""").fetchone()[0]
print({"missing_horse_count": missing})
conn.close()
'@ | python -
```

欠損がある場合のみ、DIFN 更新を実行します。

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe sync `
  --mode incremental `
  --dataspec DIFN `
  --option 1 `
  --config E:\keiba-media-platform\config\local.main_snapshot.json
```

## 6. 更新後サマリ確認

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe db-summary `
  --config E:\keiba-media-platform\config\local.main_snapshot.json
```

最低限確認すること:

- `races` / `entries` / `results` / `payouts` が増えているか
- 対象週の `races.date` が入っているか
- `entries` と `results` の件数差が不自然に大きくないか
- `payouts` が対象レースに入っているか
- `checkpoints` が更新されているか

対象期間の件数を確認する例:

```powershell
@'
import sqlite3

db = r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db"
start_date = "2026-07-04"
end_date = "2026-07-12"
conn = sqlite3.connect(db)
conn.row_factory = sqlite3.Row

for table in ["races", "entries", "results", "payouts"]:
    if table == "races":
        sql = "SELECT COUNT(*) FROM races WHERE date BETWEEN ? AND ?"
    else:
        sql = f"""
        SELECT COUNT(*)
        FROM {table} t
        JOIN races r ON r.race_id = t.race_id
        WHERE r.date BETWEEN ? AND ?
        """
    print(table, conn.execute(sql, [start_date, end_date]).fetchone()[0])

print("date_range", dict(conn.execute("SELECT MIN(date) AS min_date, MAX(date) AS max_date FROM races").fetchone()))
conn.close()
'@ | python -
```

## 7. Time Index再生成

現時点では差分生成ではなく、全期間再生成を基本にします。2016-2026 全期間でも実行時間が許容範囲のため、運用の単純さを優先します。

`<END_DATE>` は正式結果を取り込んだ最新日付に置き換えます。

## 7.0 Feature / Agent run の週次運用方針

週次更新では、Core DB を最新化した後に Feature を更新する。
ただし、すべての Feature を毎週全期間再生成する必要はない。

原則:

- `result_time_index_scores` は全期間再生成を基本にする
- `runner_feature_time_index` は全期間再生成を基本にする
- `runner_feature_condition` / `runner_feature_pace` は当面全期間再生成でも許容範囲だが、将来は増分化する
- `runner_feature_pedigree` は全期間再生成が数時間規模で重いため、週次では追加・更新対象期間のみ生成する
- `runner_feature_workout` は調教取得範囲に依存するため、週次では追加・更新対象期間のみ生成する

Agent 保存 run は原則として予想対象週・対象レースだけに絞る。

### 毎週更新する Feature

- `result_time_index_scores`
- `runner_feature_time_index`
- `runner_feature_condition`
- `runner_feature_pace`
- `runner_feature_pedigree`
- `runner_feature_workout`

Feature は同じ `feature_version` で更新し、最新DBに対する特徴量として扱う。

### 全期間再生成と増分生成の使い分け

| Feature | 週次方針 | 理由 |
| --- | --- | --- |
| `result_time_index_scores` | 全期間再生成 | baseline 再計算を単純に保つため |
| `runner_feature_time_index` | 全期間再生成 | 実行時間が許容範囲で、運用が単純なため |
| `runner_feature_condition` | 当面全期間 / 将来増分 | 全期間でも実行可能だが、race単位生成できるため |
| `runner_feature_pace` | 当面全期間 / 将来増分 | 全期間でも実行可能だが、race単位生成できるため |
| `runner_feature_pedigree` | 増分生成 | 全期間生成が重く、週次運用に不向き |
| `runner_feature_workout` | 増分生成 | 調教取得範囲と対象レースに依存するため |

`runner_feature_pedigree` は `race_id` 単位で既存行を削除して再INSERTする実装であり、参照する過去走も `target_race_date` より前に限定されている。
そのため、過去の全レースを毎週再生成しなくても、追加された正式結果期間や、今後予想する対象レースだけを生成すればよい。

### 毎週全期間保存しないもの

- `agent_scores`
- `agent_predictions`
- `supervisor` prediction run
- `articles`
- `validation_runs`

これらは履歴として残るため、全期間 run を毎週保存するとDB容量と run 管理が重くなる。
全期間 Agent run は、モデル調整・Validation比較・設計確認時のみ作成する。

### 週次予想時に保存するもの

- 今週出走予定レースの各専門Agent run
- 今週出走予定レースの supervisor run
- その supervisor run から生成した Article / WordPress draft
- レース後の quick validation / official validation

この方針により、Feature は常に最新化しつつ、Prediction / Article / Validation の履歴は運用上必要な範囲に抑える。

```powershell
python E:\keiba-media-platform\scripts\generate_time_index_mvp.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2016-01-01 `
  --end-date <END_DATE> `
  --feature-version feature_v0.1.0
```

```powershell
python E:\keiba-media-platform\scripts\generate_runner_feature_time_index.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2016-01-01 `
  --end-date <END_DATE> `
  --feature-version feature_v0.1.0
```

## 7.1 Specialist runner feature 再生成

Time Index 系に続いて、専門Agent用の runner feature も全期間再生成する。

```powershell
python E:\keiba-media-platform\scripts\generate_runner_feature_condition.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2016-01-01 `
  --end-date <END_DATE>
```

```powershell
python E:\keiba-media-platform\scripts\generate_runner_feature_pace.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2016-01-01 `
  --end-date <END_DATE>
```

```powershell
python E:\keiba-media-platform\scripts\generate_runner_feature_pedigree.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2016-01-01 `
  --end-date <END_DATE>
```

```powershell
python E:\keiba-media-platform\scripts\generate_runner_feature_workout.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2016-01-01 `
  --end-date <END_DATE>
```

注意:

- この段階では `agent_scores` / `agent_predictions` は保存しない
- 週次予想に必要な対象レースだけ、後続のPrediction実行でrun保存する
- 全期間Agent runは、検証・調整時のみ作成する

注意:

- `result_time_index_scores` はレース後評価です。
- `runner_feature_time_index` は将来レースの予想に使う事前特徴量です。
- 既存の保存済み予想を正式結果で検証するだけなら、Feature 再生成は必須ではありません。
- 次週以降の予想に使うDBを最新化するなら、Feature 再生成まで行います。

## 8. 保存済み予想の正式Validation

正式結果で保存済み予想を検証します。

まず最新の予想runを確認します。

```powershell
python E:\keiba-media-platform\scripts\list_runs.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --type prediction `
  --latest
```

正式Validationを保存します。

```powershell
python E:\keiba-media-platform\scripts\run_validation_save.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --prediction-run-id <prediction_run_id> `
  --agent-id index_agent_v0 `
  --validation-version validation_v0.1.0
```

保存した validation run を確認します。

```powershell
python E:\keiba-media-platform\scripts\list_runs.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --type validation `
  --latest
```

集計します。

```powershell
python E:\keiba-media-platform\scripts\summarize_validation_run.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --validation-run-id <validation_run_id>
```

## 9. 速報Validationとの位置づけ

速報Validation:

- `quick_result_*` を使う
- レース直後の暫定確認
- SNS / 簡易振り返り / 速報記事向け
- 公式DB更新前の暫定値

正式Validation:

- Core DB の `results` / `payouts` を使う
- 週次の正式評価
- Agent比較、改善判断、学習用データの基準
- 将来のValidation本実装の正本

同一レースで速報Validationと正式Validationの結果が違う場合は、正式Validationを正とします。

## 10. 週次運用チェックリスト

- [ ] JRA-VAN 正式DB更新が完了している
- [ ] JV-Link メンテナンス時間中ではない
- [ ] 本体DBをバックアップした
- [ ] `db-summary` で更新前件数を確認した
- [ ] `sync --mode incremental --dataspec RACE --option 1` を実行した
- [ ] 必要な場合のみ `sync-range --dataspec RACE --option 3` で補修した
- [ ] horse coverage を確認した
- [ ] 必要な場合のみ DIFN を更新した
- [ ] 更新後 `db-summary` を確認した
- [ ] 対象週の `races` / `entries` / `results` / `payouts` 件数を確認した
- [ ] 必要に応じて Time Index / runner feature を再生成した
- [ ] 保存済み prediction run を正式Validationした
- [ ] `summarize_validation_run.py` で成績を確認した

## 11. まだ未実装・今後の改善

- 速報Validationと正式Validationの差分比較CLI
- 週次対象日を自動決定するCLI
- 公式結果更新後の振り返りArticle保存フロー
- 複数Agent横断の正式Validation集計
- Feature差分生成
- Windows タスクスケジューラによる自動化

## 12. 実行ログ

### 2026-07-13 正式結果更新

対象DB:

```text
E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db
```

バックアップ:

```text
E:\jravan\jravan_mvp_2016_2026_07_08_before_official_result_update_20260713.db
```

実行内容:

1. `db-summary` 更新前確認
2. `sync --mode incremental --dataspec RACE --option 1`
3. `db-summary` 更新後確認
4. 2026-07-11 / 2026-07-12 の件数確認
5. `generate_time_index_mvp.py --start-date 2016-01-01 --end-date 2026-07-12`
6. `generate_runner_feature_time_index.py --start-date 2016-01-01 --end-date 2026-07-12 --feature-version feature_v0.1.0`

JV-Link:

- `JVOpen` succeeded
- dataspec: `RACE`
- option: `1`
- jvOpenFromTime: `20260613000000`
- download count: `74`
- `JVRead completed`

更新前:

| table | count |
| --- | ---: |
| races | 57,708 |
| entries | 721,124 |
| results | 721,124 |
| payouts | 290,707 |
| result_time_index_scores | 721,124 |
| runner_feature_time_index | 721,124 |

更新後:

| table | count |
| --- | ---: |
| races | 57,780 |
| entries | 722,070 |
| results | 722,070 |
| payouts | 291,286 |
| race_laps | 287,696 |
| race_pace_metrics | 57,780 |
| odds_snapshots | 953,374 |
| result_time_index_scores | 722,070 |
| runner_feature_time_index | 722,070 |

日付範囲:

| item | value |
| --- | --- |
| min(date) | 2016-01-01 |
| max(date) | 2026-07-12 |

対象週:

| date | races | entries | results | finish_time | last3f | payout_races | payout_rows |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-07-11 | 36 | 476 | 476 | 476 | 476 | 36 | 291 |
| 2026-07-12 | 36 | 470 | 470 | 470 | 470 | 36 | 288 |

品質確認:

- `missing_horses`: `0`
- `entries_without_race`: `0`
- `results_without_race`: `0`
- 対象週の `entries` / `results` 差分: `0`
- DIFN更新は不要と判断

Time Index:

| item | value |
| --- | ---: |
| baseline_count | 3,341 |
| result_time_index_scores | 722,070 |
| baseline_missing | 655 |
| min_score | 22.0 |
| max_score | 108.0 |
| avg_score | 60.481 |

runner_feature_time_index:

| item | value |
| --- | ---: |
| rows | 722,070 |
| no_prior_runs | 75,384 |
| avg_feature_confidence | 0.6751 |

メモ:

- 今回は正式結果更新と Time Index 系の再生成まで実施した。
- `condition` / `pace` は一度全期間再生成した。
- `pedigree` は全期間再生成を開始したが、数時間規模で重いため停止し、追加期間のみの増分生成へ切り替えた。
- `workout` は追加期間のみ増分生成した。
- 保存済み予想の正式Validationは、対象 prediction_run を決めて別途実行する。

Specialist runner feature 更新:

| Feature | version | 対象 | rows | 実行時間 |
| --- | --- | --- | ---: | ---: |
| condition | `feature_v0.3.0` | 2016-01-01〜2026-07-12 | 722,070 | 約651秒 |
| pace | `feature_v0.5.2` | 2016-01-01〜2026-07-12 | 722,070 | 約690秒 |
| pedigree | `feature_v0.4.1` | 2026-07-11〜2026-07-12 | 946 | 約81秒 |
| workout | `feature_v0.2.0` | 2026-07-11〜2026-07-12 | 946 | 約4秒 |

追加期間 `2026-07-11〜2026-07-12` のFeature確認:

| Feature | rows |
| --- | ---: |
| entries | 946 |
| runner_feature_condition | 946 |
| runner_feature_pace | 946 |
| runner_feature_pedigree | 946 |
| runner_feature_workout | 946 |

coverage:

- `pedigree_feature_confidence > 0`: 908 / 946
- `pedigree avg confidence`: 0.7151
- `workout_feature_confidence > 0`: 783 / 946
- `workout avg confidence`: 0.6888
