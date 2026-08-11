# 速報結果取得運用

## 目的

レース後の速報結果を JRA-VAN 速報系データから取得し、予想の簡易振り返りに使える形で保存する。

速報結果は正式な Core DB の `results` / `payouts` には直接書き込まない。速報は訂正・段階更新される可能性があるため、`quick_result_*` テーブルに snapshot として保存する。

## 取得元

JRA-VAN JV-Link の速報系データを使う。

- dataspec: `0B12`
- 名称: 速報レース情報（成績確定後）
- record:
  - `RA`: レース詳細
  - `SE`: 馬毎レース情報
  - `HR`: 払戻
- 提供単位: 開催日単位またはレース毎
- 提供期間: 1週間

`0B12` は `JVRTOpen` で race_id を key にして取得する。

## 保存先

```text
quick_result_snapshots
quick_result_runners
quick_result_payouts
```

保存方針:

- `quick_result_snapshots`: 取得単位を保存する。
- `quick_result_runners`: 馬ごとの速報着順、人気、単勝オッズを保存する。
- `quick_result_payouts`: 速報払戻を保存する。
- `results` / `payouts` は更新しない。

## 事前確認

SDK構造体パスを設定する。

```powershell
$env:JVLINK_SDK_STRUCT_PATH='E:\shin-keiba\JRA-VAN Data Lab. SDK Ver4.9.0.2\JV-Data構造体\C#版\JVData_Struct.cs'
```

DBに schema を作成する。

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe init-db `
  --config E:\keiba-media-platform\config\local.main_snapshot.json
```

## 取得コマンド

単一レース:

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe sync-quick-results `
  --race-id 2026071202011001 `
  --dataspec 0B12 `
  --config E:\keiba-media-platform\config\local.main_snapshot.json
```

複数レース:

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe sync-quick-results `
  --race-id 2026071202011001,2026071202011002 `
  --dataspec 0B12 `
  --config E:\keiba-media-platform\config\local.main_snapshot.json
```

## 確認コマンド

DB全体の行数確認:

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe db-summary `
  --config E:\keiba-media-platform\config\local.main_snapshot.json
```

1レース分の速報結果 preview:

```powershell
python E:\keiba-media-platform\scripts\preview_quick_results.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --race-id 2026071202011001
```

JSON確認:

```powershell
python E:\keiba-media-platform\scripts\preview_quick_results.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --race-id 2026071202011001 `
  --json
```

## 検証済み結果

検証DB `E:\jravan\jravan_racecard_test.db` で以下を確認済み。

- race_id: `2026071202011001`
- dataspec: `0B12`
- snapshot: 1件
- runners: 12件
- payouts: 8件
- record source: `RA / SE / HR`

## 正式DB更新との違い

速報結果:

- `0B12` を使う。
- `quick_result_*` に保存する。
- レース直後の振り返り、速報記事、SNS向け確認に使う。
- 訂正や段階更新があり得る。

正式DB更新:

- 通常の `RACE` / `DIFN` 更新を使う。
- Core DB の `results` / `payouts` を更新する。
- Feature 再生成、Prediction Validation、学習用データに使う。

## 次に作るもの

- 速報Validation結果から、記事・SNS・AIキャラクター向けの振り返り素材を作る処理。
- 複数race_idをまとめて速報Validationするバッチ処理。
- `0B14` の取消・除外、馬場変更、騎手変更を racecard / result snapshot に反映する処理。

## 速報Validation

速報Validationは、保存済み予想と `quick_result_*` を照合して、レース直後の暫定的な当たり外れを判定する処理です。

正式Validationではありません。正式評価は、翌週以降に JRA-VAN の通常 `RACE` 更新で Core DB の `results / payouts` が更新されたあとに行います。

### 保存コマンド

```powershell
python E:\keiba-media-platform\scripts\run_quick_validation_save.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --prediction-run-id <prediction_run_id> `
  --race-id <race_id> `
  --agent-id index_agent_v0
```

任意の速報snapshotを指定する場合:

```powershell
python E:\keiba-media-platform\scripts\run_quick_validation_save.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --prediction-run-id <prediction_run_id> `
  --race-id <race_id> `
  --quick-result-snapshot-id <quick_result_snapshot_id> `
  --agent-id index_agent_v0
```

### Preview

```powershell
python E:\keiba-media-platform\scripts\preview_quick_validation.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --quick-validation-run-id <quick_validation_run_id>
```

JSON:

```powershell
python E:\keiba-media-platform\scripts\preview_quick_validation.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --quick-validation-run-id <quick_validation_run_id> `
  --json
```

### 保存先

```text
quick_validation_runs
quick_validation_results
```

### 判定内容

- 本命が勝ったか
- 本命が3着以内か
- 印を打った馬が何頭3着以内に入ったか
- 勝ち馬に印があったか
- 印馬の単勝・複勝を単純購入した場合の速報ベースROI
- 本命が着順なしの場合は、取消・除外などの可能性を残して `top_pick_finish_position = NULL` として扱う

### 検証済み例

```text
race_id: 2026070510020403
prediction_run_id: prediction_v0_1_0_20210101_20260708_20260708105248
quick_result_snapshot_id: quick_result_2026070510020403_0B12_20260712154504
quick_validation_run_id: quick_validation_v0_1_0_prediction_v0_1_0_20210101_20260708_20260708105248_2026070510020403_20260712154624
```

結果:

- top_pick_finish_position: `NULL`
- top_pick_win: `0`
- top_pick_place: `0`
- marked_horses_in_top3: `1`
- quick_review_summary: `速報判定: 本命は着順なし。印内から1頭が3着以内。`

## 速報振り返りArticle

速報Validation結果から、速報振り返り用の記事を生成できる。

Article層では通常の予想記事と分け、以下のように保存する。

- `article_type`: `quick_review`
- `article_version`: `quick_review_article_v0.1.0`
- `run_mode`: `manual_quick_review_save`
- `status`: `draft`

### Preview

```powershell
python E:\keiba-media-platform\scripts\generate_quick_review_article_preview.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --quick-validation-run-id <quick_validation_run_id>
```

Markdown / JSON をファイル出力する場合:

```powershell
python E:\keiba-media-platform\scripts\generate_quick_review_article_preview.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --quick-validation-run-id <quick_validation_run_id> `
  --output-md E:\keiba-media-platform\docs\preview\<race_id>_quick_review.md `
  --output-json E:\keiba-media-platform\docs\preview\<race_id>_quick_review_input.json
```

### Save

```powershell
python E:\keiba-media-platform\scripts\run_quick_review_article_save.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --quick-validation-run-id <quick_validation_run_id>
```

### 保存済みArticle確認

```powershell
python E:\keiba-media-platform\scripts\preview_saved_article.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --article-generation-run-id <article_generation_run_id>
```

run一覧確認:

```powershell
python E:\keiba-media-platform\scripts\list_runs.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --type article `
  --latest
```

### 検証済み保存例

```text
quick_validation_run_id:
quick_validation_v0_1_0_prediction_v0_1_0_20210101_20260708_20260708105248_2026070510020403_20260712154624

article_generation_run_id:
quick_review_article_v0_1_0_2026070510020403_20260713004030

article_id:
quick_review_article_2026070510020403_b58f7c46

section_count:
5
```
