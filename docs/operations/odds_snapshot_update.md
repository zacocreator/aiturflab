# Odds Snapshot Update

## Purpose

出馬表previewで、予想時点の単勝オッズから `popularity / win_odds / value_score` を使えるようにする。

出馬表本体は `racecard_snapshots / racecard_entries` に保存し、オッズは時点差分を持つ別データとして `odds_snapshots` に保存する。

## Current Decision

単勝・複勝オッズは `JVRTOpen` で取得する。

- dataspec: `0B30`
- key: `race_id`
- record type: `O1`
- target table: `odds_snapshots`

`JVOpen` ではなく `JVRTOpen` を使う。`0B30` は race_id 単位のリアルタイム系データとして扱う。

## Stored Data

`0B30 / O1` から、以下を `odds_snapshots` に保存する。

- `WIN`: 単勝
- `PLACE`: 複勝
- `QUINELLA`: 枠連/馬連系の組み合わせ
- `TRIO`: 3連複系
- `TRIFECTA`: 3連単系

出馬表previewで現時点で使うのは `WIN` のみ。

## Command

検証用DBでの実行例:

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe sync-odds `
  --race-id 2026071202011001 `
  --dataspec 0B30 `
  --config E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\appsettings.racecard_update.example.json
```

複数raceを指定する場合:

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe sync-odds `
  --race-id 2026071202011001,2026071202011002 `
  --dataspec 0B30 `
  --config E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\appsettings.racecard_update.example.json
```

## Confirmed Result

検証DB:

```text
E:\jravan\jravan_racecard_test.db
```

確認race:

```text
2026071202011001
```

保存結果:

```text
WIN: 12 rows
PLACE: 12 rows
QUINELLA: 66 rows
TRIO: 220 rows
TRIFECTA: 1320 rows
```

`WIN` は12頭立ての単勝として正常に利用できた。

## Preview Connection

`RacecardIndexAgentV0Preview` は `odds_snapshots` の最新 `WIN` を読む。

処理方針:

1. `race_id` の最新 `captured_at` を取得する。
2. `bet_type = 'WIN'` の `selection_key` を馬番として読む。
3. `win_odds` の昇順から `popularity` を作る。
4. `popularity / win_odds` が取れた場合のみ value logic を有効化する。
5. 取得できない場合は value logic を無効化し、strength中心のpreviewに戻す。

確認済み:

```text
market_data_available: true
value_score_policy: enabled_from_odds_snapshots
```

## Main DB Policy

`sync-odds` が検証DBで通った後は、本体DBにも `odds_snapshots` テーブルを追加してよい。

理由:

- オッズは race_id に紐づく予想時点データであり、Feature / Prediction / Validation から参照する。
- 別DBにすると、prediction_run と odds snapshot の対応管理が複雑になる。
- 同一DB内の別テーブルに分ける方が、Core / Snapshot / Prediction の接続が安定する。

本体DBへ適用する場合の手順:

1. 本体DBをバックアップする。
2. 本体DB向けconfigで `init-db` を実行する。
3. `odds_snapshots` が作成されたことを確認する。
4. `sync-odds` を対象race_idに対して実行する。
5. 出馬表previewで `market_data_available = true` を確認する。

`init-db` は `CREATE TABLE IF NOT EXISTS` ベースのため、既存テーブルのデータは削除しない。

## Current Limitations

- 現時点で preview に使うのは単勝 `WIN` のみ。
- 複勝 `PLACE` は保存済みだが value_score には未接続。
- オッズは取得時点の snapshot であり、最終オッズとは別物として扱う。
- 発走直前オッズの連続取得や時系列分析は未実装。
- 取消・除外を `racecard_entries.entry_status` へ反映する処理は別課題。
