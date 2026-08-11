# Racecard Acquisition Plan

## Purpose

出馬表を予想時点データとして保存するための運用計画を整理する。

Core DB の `entries / results` は最終的な出走・結果データとして扱う。一方、予想運用では「その時点で見えていた出馬表」を固定する必要があるため、出馬表は `racecard_snapshots / racecard_entries` として別管理する。

## Current Decision

最新出馬表の取得元は `RACE` を本線にする。

SDK仕様書では、`RACE` に以下の段階のレース情報が含まれる。

- 木曜 16:30頃: 出走馬名表発表時点のレース情報。枠番・馬番なし。
- 木曜 20:00頃: 出走馬名表発表時点のレース情報。略称など補完後。
- 金曜 / 土曜 12:00頃: 出馬表発表時点のレース情報。枠番・馬番あり。
- 月曜 14:00頃: 確定レース情報。
- 除外情報は `JG` として同じ `RACE` 系で流れる。

`TCVN / RCVN` は補てん情報であり、通常の出馬表本体ではなく、関連マスタや過去走の補完用途と見る。

## Dialog Policy

JV-Link SDK 側のダウンロードダイアログをコードから完全に抑止する専用APIは確認できていない。

`JVSetUIProperties()` はSDKサンプル上「JVLink設定画面表示」であり、無人実行フラグではない。

出馬表取得では以下を基本方針にする。

- `option=2` の今週データを使う。
- `option=3 / 4` のセットアップ系は通常の出馬表更新では使わない。
- 固定cacheを使い、毎回新規cacheを作らない。
- ダウンロード待機は通常どおり行う。
- ダイアログが出る場合はJV-Link設定画面側で一度設定し、以降は固定cacheで運用する。

## Test Paths

検証用:

- DB: `E:\jravan\jravan_racecard_test.db`
- cache: `E:\jravan\cache_racecard_test`
- config: `jvlink-batch/src/JvDataBatch/appsettings.racecard_update.example.json`

本体DB:

- `E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db`

本体DBへ入れる前に、検証用DB/cacheで必ず確認する。

## Confirmed Probe Results

2026-07-12 時点の確認結果。

`TCVN / RCVN`:

- `TCVN option=1 / 3`: `rc=-111`
- `RCVN option=1 / 3`: `rc=-111`
- 空fromTimeでは `rc=-112`

`RACE option=2`:

- `JVOpen rc=0`
- `fromTime=20260701000000`
- `JG -> RA -> SE` の順で読めることを確認
- `RA` はレース情報
- `SE` は馬毎レース情報、出馬表明細として利用可能
- `JG` は競走馬除外情報

## Safe Scan Command

SQLiteへ保存せず、JVReadのレコード種別だけ確認する。

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe scan-jvread-types `
  --dataspec RACE `
  --option 2 `
  --from-time 20260701000000 `
  --max-reads 5000 `
  --stop-types SE `
  --config E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\appsettings.racecard_update.example.json
```

確認済み例:

- `JG`: 497件
- `RA`: 36件
- `SE`: 1件目で停止

## Racecard Sync Command

検証用DBへ `racecard_*` として保存する。

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe sync-entries `
  --from 2026-07-11 `
  --to 2026-07-12 `
  --dataspec RACE `
  --option 2 `
  --config E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\appsettings.racecard_update.example.json
```

このコマンドは以下を行う。

- `RACE option=2` でJVOpenする
- JVOpenに渡す `fromTime` は開始時刻1点にする
- `to` は保存対象のrace_id日付フィルタとして使う
- `RA` から `races` を保存する
- `SE` から `racecard_entries` を保存する
- `results` は保存しない
- Coreの `entries` も保存しない
- `racecard_snapshots` に取得単位を保存する

## Confirmed Save Result

検証DBでの確認結果。

```text
races: 36
racecard_snapshots: 36
racecard_entries: 470
entries: 0
results: 0
```

これにより、出馬表snapshotと結果データの分離は確認済み。

## Preview Command

```powershell
python E:\keiba-media-platform\scripts\preview_racecards.py `
  --db-path E:\jravan\jravan_racecard_test.db `
  --start-date 2026-07-11 `
  --end-date 2026-07-12 `
  --limit 3 `
  --json
```

確認済み項目:

- `racecard_entries` が優先利用される
- race単位で出走馬一覧が取得できる
- 枠番、馬番、馬名、騎手、斤量が取得できる
- 人気、オッズ、馬体重はこの段階ではnull

## Known Limitations

- `race_name` が `UNKNOWN RACE` になるケースがあるため、RA parserのレース名取得は追加確認が必要。
- `field_size` が0になるケースがあるため、出走頭数は当面 `racecard_entries` 件数を優先する。
- 人気、オッズ、馬体重は出馬表取得だけでは埋まらない。
- 取消・除外の `JG` は取得確認済みだが、`racecard_entries.entry_status` への反映は未実装。
- 本体DBへの投入は未実施。

## Next Steps

1. `JG` を `racecard_entries.entry_status` に反映する。
2. RA parserの `race_name / field_size` を確認する。
3. 本体DB投入前に検証DBをクリーン再作成して再実行する。
4. 本体DBをバックアップしてから `sync-entries` を実行する。
5. Prediction入力を `racecard_entries` 優先に切り替える。
6. odds/body weight snapshotは別フェーズで追加する。
