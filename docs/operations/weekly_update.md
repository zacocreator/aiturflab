# Weekly Update

## 目的

週次で手動更新するための手順です。

現時点では自動化しません。以下の順番で人手実行します。

1. RACE を更新
2. 必要に応じて DIFN を更新
3. DB の件数と品質を確認
4. Time Index を全期間再生成

## 対象

- DB: `E:\jravan\jravan_mvp_2016_2024_race_difn.db`
- Cache: `E:\jravan\cache_mvp_test`
- RACE 更新範囲: `2025-01-01` から現在
- DIFN 更新範囲: `2025-01-01` から現在

## 事前確認

- JV-Link SDK の参照設定が有効
- `JvDataBatch.exe` がビルド済み
- `E:\jravan\jravan_mvp_2016_2024_race_difn.db` のバックアップ確認
- `SavePath` と `SqlitePath` が意図したファイルを向いていることを確認

## 1. RACE 更新

まず `RACE` を追加取得します。

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe sync-range --from 2025-01-01 --to 2026-07-08 --chunk-days 400 --dataspec RACE --option 3 --config E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\appsettings.race_mvp_test.json
```

メモ:

- `to` は実行日に合わせて更新する
- 年またぎのずれを避けるため、必要なら複数ブロックに分ける
- 長期間一括で挙動が不安定なら、年単位または複数年単位で分ける

推奨分割例:

```text
2025-01-01 .. 2025-12-31
2026-01-01 .. 実行日
```

## 2. DIFN 更新

RACE 更新後に `DIFN` を更新します。

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe sync-range --from 2025-01-01 --to 2026-07-08 --chunk-days 800 --dataspec DIFN --option 3 --config E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\appsettings.race_mvp_test.json
```

メモ:

- `DIFN` は現在の実装で `horses` と `pedigree_ancestors` のみ保存する
- まずは `2025-01-01` 以降で十分
- 大きな血統更新が必要なときだけ過去範囲の再取得を検討する

## 3. 更新後の件数確認

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe db-summary --config E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\appsettings.race_mvp_test.json
```

## 4. 更新後の品質確認

最低限、以下を確認します。

- `races` の `min(date)` / `max(date)`
- `entries` / `results` が親 `race_id` を持つか
- `entries/results` の `horse_id` が `horses` に存在するか
- `finish_time` 欠損が急増していないか
- `field_size` と `entries` の差分が急増していないか

確認例:

```powershell
@'
import sqlite3
conn = sqlite3.connect(r'E:\jravan\jravan_mvp_2016_2024_race_difn.db')
cur = conn.cursor()
print('race_range', cur.execute("select min(date), max(date) from races").fetchone())
print('entries_without_race', cur.execute("select count(*) from entries e left join races r on r.race_id=e.race_id where r.race_id is null").fetchone()[0])
print('results_without_race', cur.execute("select count(*) from results s left join races r on r.race_id=s.race_id where r.race_id is null").fetchone()[0])
conn.close()
'@ | python -
```

## 5. Time Index 全再生成

更新後は差分ではなく全期間再生成します。

```powershell
python E:\keiba-media-platform\scripts\generate_time_index_mvp.py --db-path E:\jravan\jravan_mvp_2016_2024_race_difn.db --start-date 2016-01-01 --end-date 2026-07-08
```

## 6. Time Index 再生成後の確認

- `result_time_index_scores` 件数
- `baseline_id is null` 件数
- `match_level` 別採用件数
- `time_index_score >= 100` 件数
- `time_index_score >= 110` 件数

確認例:

```powershell
@'
import sqlite3
conn = sqlite3.connect(r'E:\jravan\jravan_mvp_2016_2024_race_difn.db')
cur = conn.cursor()
print('score_rows', cur.execute("select count(*) from result_time_index_scores where feature_version='feature_v0.1.0'").fetchone()[0])
print('baseline_missing', cur.execute("select count(*) from result_time_index_scores where feature_version='feature_v0.1.0' and baseline_id is null").fetchone()[0])
print('score_ge_100', cur.execute("select count(*) from result_time_index_scores where feature_version='feature_v0.1.0' and time_index_score >= 100").fetchone()[0])
print('score_ge_110', cur.execute("select count(*) from result_time_index_scores where feature_version='feature_v0.1.0' and time_index_score >= 110").fetchone()[0])
conn.close()
'@ | python -
```

## 現時点の手動運用ルール

- まずは `RACE` を優先して更新する
- `DIFN` は週次または必要時に更新する
- 更新後は Quality Check を挟む
- Time Index は毎回 `2016-01-01` から当日まで全再生成する
- 自動化は後回しにする

