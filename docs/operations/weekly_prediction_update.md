# Weekly Prediction Update Runbook

更新日: 2026-07-29

このRunbookは、Codexで週次の出馬表ベース予想記事を一貫して作成し、WordPress `race_prediction` draftへ反映するための短期運用手順です。

## 目的

毎週の予想更新で、以下を毎回同じ順序・同じ検証基準で実行する。

1. 出馬表snapshotを取得する
2. 速報オッズsnapshotを取得する
3. Score Agentの予想runを保存する
4. LLM Character Agentの予想runを保存する
5. Structured Article JSON / Markdownを生成する
6. WordPress `race_prediction` draftを作成または更新する
7. 機械検証結果と作業ログを残す

## 標準コマンド

対象日を指定して、原則この1コマンドを実行する。

```powershell
python E:\keiba-media-platform\scripts\run_weekly_prediction_update.py `
  --date YYYY-MM-DD `
  --mode prediction-wordpress
```

WordPressへ送らず、取得・予想・記事生成・検証だけ確認する場合:

```powershell
python E:\keiba-media-platform\scripts\run_weekly_prediction_update.py `
  --date YYYY-MM-DD `
  --mode prediction-only
```

特定レースだけ確認する場合:

```powershell
python E:\keiba-media-platform\scripts\run_weekly_prediction_update.py `
  --date YYYY-MM-DD `
  --race-id 2026072601010201 `
  --mode prediction-wordpress
```

## デフォルト設定

- Workspace: `E:\keiba-media-platform`
- Main DB: `E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db`
- JV-Link config: `E:\keiba-media-platform\config\local.main_snapshot.json`
- WordPress config: `E:\keiba-media-platform\config\local.wordpress.json`
- C# batch: `E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\x86\Debug\net8.0-windows\JvDataBatch.exe`
- Score run id: `racecard_prediction_<yyyymmdd>_all_<yyyymmdd>`
- Character agent: `index_llm_character_agent_v0`
- Character run id: `index_llm_character_agent_v0_<yyyymmdd>_all_<race_id>`
- WordPress status: `draft`
- Race status: `published`

## 実行フロー

### 1. 事前確認

- `config/local.main_snapshot.json` が存在すること
- `config/local.wordpress.json` が存在すること
- `JvDataBatch.exe` が存在すること
- WordPress `CharacterIds.index_llm_character_agent_v0` が `8` であること
- 既知問題は `docs/operations/wordpress_race_prediction_known_issues_20260725.md` を参照すること

### 2. 出馬表取得

通常は対象日の前日から `RACE option=2` で取得する。

```powershell
JvDataBatch.exe sync-entries `
  --from <date - 1 day> `
  --to <date> `
  --dataspec RACE `
  --option 2 `
  --config E:\keiba-media-platform\config\local.main_snapshot.json
```

注意:

- 対象日そのものから取得して0件になる場合があるため、標準は前日開始にする
- 保存先は `racecard_snapshots / racecard_entries`
- Core `entries / results` はこの処理では更新しない

### 3. 速報オッズ取得

`racecard_entries` から対象日の `race_id` を抽出し、`0B30` を取得する。

一括取得が失敗した場合は、同じレース一覧を個別に再試行する。個別再試行で失敗が残った場合、対象レースをレポートへ記録して停止または継続判断する。

### 4. Score Agent保存

```powershell
python E:\keiba-media-platform\scripts\run_racecard_prediction_save.py `
  --racecard-db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --feature-db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date YYYY-MM-DD `
  --end-date YYYY-MM-DD `
  --prediction-run-id racecard_prediction_<yyyymmdd>_all_<yyyymmdd>
```

期待値:

- `race_count` が対象レース数と一致
- `error_count = 0`
- `agent_scores_count = 出走頭数 x 5`
- `agent_predictions_count = 出走頭数 x 5`

### 5. LLM Character Agent保存

各race_idについて実行する。

```powershell
python E:\keiba-media-platform\scripts\run_llm_character_agent_v0.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --source-prediction-run-id <score_run_id> `
  --race-id <race_id> `
  --prediction-run-id <character_run_id> `
  --character index `
  --save `
  --output-json E:\keiba-media-platform\docs\preview\llm_index_character_save_<race_id>_<yyyymmdd>_all.json
```

### 6. Structured Article生成

```powershell
python E:\keiba-media-platform\scripts\build_structured_article_preview.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --prediction-run-id <character_run_id> `
  --race-id <race_id> `
  --agent-id index_llm_character_agent_v0 `
  --include-agent-id-in-filename
```

出力:

- `docs/preview/structured_articles/<race_id>_index_llm_character_agent_v0_structured_article.json`
- `docs/preview/structured_articles/<race_id>_index_llm_character_agent_v0_structured_article.md`

### 7. WordPress draft更新

```powershell
python E:\keiba-media-platform\scripts\publish_race_prediction_to_wordpress.py `
  --config-path E:\keiba-media-platform\config\local.wordpress.json `
  --json-path <structured_article.json> `
  --markdown-path <structured_article.md> `
  --status draft `
  --race-status published `
  --update-existing `
  --skip-schema-check
```

注意:

- 現状のWordPress側REST schemaでは一部 `_aikl_*` metaが完全保証されないため、短期運用では `--skip-schema-check` を使う
- 表示確認の主対象は `post_content` とWordPressのdraft画面
- `_aikl_race_commentary` の文字化け・未更新は既知問題として扱う

## 機械検証

完了後、最低限以下を確認する。

- `racecard_entries`: 対象日の race数と出走頭数
- `odds_snapshots`: 対象日の race数
- `agent_scores`: Score runの race数と行数
- `agent_predictions`: LLM Character runの race数
- Structured Article JSON件数
- `marks[].horse_number` が0またはnullでない
- `title` が日付付きではなくレース名のみ
- `predictor_name` が `野原しすう`
- `race_highlight` に記事全文が混入していない
- WordPress更新の失敗が0件

## レポート

実行ごとに以下へMarkdownレポートを保存する。

```text
E:\keiba-media-platform\docs\operations\reports\weekly_prediction_update_YYYYMMDD_HHMMSS.md
```

レポートには以下を含める。

- 実行日時
- 対象日
- 実行mode
- race数、出走頭数、オッズ取得件数
- Score run id
- WordPress post id一覧
- 失敗レース一覧
- 検証issue一覧
- 既知問題メモ

## Codexへの依頼文

短期運用では、Codexに以下のように依頼する。

```text
docs/operations/weekly_prediction_update.md を読んで、
YYYY-MM-DD の週次予想更新を実行してください。
失敗した取得処理は再試行し、WordPress更新後に検証レポートを確認してください。
```
