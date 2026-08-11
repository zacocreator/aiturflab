# Prediction / Article / Validation Manual

## 1. 目的

Prediction / Article / Validation の保存系を、手動で安定実行するための運用メモ。

対象は以下。

- Prediction Agent v0 の保存実行
- 保存済み Prediction の Validation 実行
- 保存済み Prediction からの Article 保存実行
- 保存済みデータの preview

対象 DB:

- `E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db`

---

## 2. 現在の前提

前提として以下が完了していること。

- `RACE / DIFN` の取得完了
- `result_time_index_scores` 生成完了
- `runner_feature_time_index` 生成完了
- Prediction Agent v0 実装完了

現在の主系統は以下。

1. `runner_feature_time_index` から Prediction を保存
2. 保存済み Prediction から Validation を保存
3. 保存済み Prediction から Article を保存

---

## 3. Mark 表示について

### 3.1 結論

`agent_predictions.mark` の保存値自体は壊れていない。

SQLite 上では `◎ / ○ / ▲ / △ / ☆` の UTF-8 文字として保存されている。

### 3.2 一部端末で `БЭ` のように見える理由

一部の JSON 出力や端末表示では、印記号が文字化けしたように見えることがある。
これは保存値の破損ではなく、表示側の文字処理差異によるもの。

### 3.3 運用時の確認方法

Validation 系の preview / save 出力では、以下も併せて確認する。

- `mark_name`
  - `honmei / taikou / value / delta / star`
- `mark_unicode_escape`
  - `\u25ce / \u25cb / \u25b2 / \u25b3 / \u2606`

これを正式な確認値とする。

### 3.4 旧 run の扱い

初期の 2024-01 / 2024通年の試行 run も、DB保存値自体は破損していない。
ただし運用上は混乱を避けるため、日常確認では最新 run を使う。

推奨:

- routine validation / article 確認には最新の `prediction_run_id` を使う
- 初期の試行 run は参考比較用として残す

---

## 4. Prediction 保存

### 3.5 run 確認 CLI

保存系の手動運用に入る前に、まず `list_runs.py` で最新 run を確認する。

最新 run を型ごとに確認する例:

```powershell
python scripts\list_runs.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --type all `
  --latest `
  --json
```

個別確認例:

```powershell
python scripts\list_runs.py --type prediction --latest
python scripts\list_runs.py --type validation --latest
python scripts\list_runs.py --type article --latest
python scripts\list_runs.py --type article --race-id 2024010606010101
```

主な確認項目:

- `run_type`
- `run_id`
- `race_id`
- `target_info`
- `prediction_run_id`
- `status`
- `version`
- `created_at`
- `started_at`
- `finished_at`
- `error_message`

### 4.1 用途

- `agent_scores`
- `agent_predictions`
- `prediction_runs`

を保存する。

### 4.2 実行コマンド例

```powershell
python scripts\run_prediction_agent_v0_save.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2021-01-01 `
  --end-date 2026-07-08 `
  --feature-version feature_v0.1.0
```

### 4.3 確認項目

- `prediction_run_id`
- `agent_scores_count`
- `agent_predictions_count`
- `mark_counts`

### 4.4 補足

`agent_predictions.metadata_json` に以下が保存される。

- `strength_score`
- `strength_rank`
- `normalized_score`
- `value_score`
- `value_rank`
- `popularity_rank`
- `win_odds`
- `feature_confidence`
- `recent_n_runs`
- `days_since_last_race`
- `danger_flag`

---

## 5. Validation 保存

### 5.1 用途

保存済み Prediction から以下を保存する。

- `validation_runs`
- `validation_race_results`
- `validation_horse_results`

### 5.2 実行コマンド例

```powershell
python scripts\run_validation_save.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --prediction-run-id prediction_v0_1_0_20210101_20260708_20260708105248
```

### 5.3 確認項目

- `validation_run_id`
- `race_count`
- `horse_count`
- `mark_counts`
- `strength_rank_1`

### 5.4 mark 確認

`mark_counts` では以下も確認する。

- `mark_name`
- `mark_unicode_escape`

例:

- `honmei` = `\u25ce`
- `taikou` = `\u25cb`
- `value` = `\u25b2`
- `delta` = `\u25b3`
- `star` = `\u2606`

---

## 6. Validation Preview

### 6.1 用途

保存済み Validation を race / horse 単位で読み返す。

### 6.2 実行コマンド例

```powershell
python scripts\preview_saved_validation.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --validation-run-id validation_v0_1_0_prediction_v0_1_0_20210101_20260708_20260708105248_20260709014455 `
  --race-limit 3 `
  --horse-limit 10
```

### 6.3 確認項目

- `validation_run.status`
- `race_results[].marks_hit_summary_json`
- `horse_results[].mark_name`
- `horse_results[].mark_unicode_escape`
- `horse_results[].evaluation_result`

### 6.4 備考

`marks_hit_summary` は JSON 文字列のまま保持しつつ、
preview では `marks_hit_summary_json` にも展開している。

---

## 7. Article 保存

### 7.1 用途

保存済み Prediction から以下を保存する。

- `article_generation_runs`
- `articles`
- `article_sections`

### 7.2 実行コマンド例

```powershell
python scripts\run_article_generation_save.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --prediction-run-id prediction_v0_1_0_20210101_20260708_20260708105248 `
  --race-id 2024010606010101
```

### 7.3 確認項目

- `article_generation_run_id`
- `article_id`
- `section_count`
- `title`
- `summary`

---

## 8. Article Preview

### 8.1 用途

保存済み Article を本文・section 単位で読み返す。

### 8.2 実行コマンド例

```powershell
python scripts\preview_saved_article.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --article-generation-run-id article_v0_1_0_2024010606010101_20260708165813
```

### 8.3 確認項目

- `article.title`
- `article.summary`
- `article.body_markdown`
- `sections[].section_type`
- `sections[].content_markdown`

---

## 9. 推奨の手動実行順

通常は以下の順で実行する。

1. Prediction 保存
2. Validation 保存
3. Validation preview
4. Article 保存
5. Article preview

---

## 10. 現時点の推奨対象

手動運用確認の基準としては、以下を優先する。

- 最新の `prediction_run_id`
- 最新の `validation_run_id`
- 最新の `article_generation_run_id`

2024-01 の小範囲 run は検証履歴として残してよいが、日常運用の代表値にはしない。

---

## 11. 次段の候補

この manual の次に着手しやすいのは以下。

- `Prediction / Validation / Article` の run 一覧 CLI
- `article_revisions / article_sources` の追加
- Validation 集計の summary CLI 追加
- Article テンプレート改善
## 12. Workout Supplement Check

When `runner_feature_workout` exists in the same DB, the Article layer can attach workout supplements to major marked horses.

Example flow:

```powershell
python scripts\generate_runner_feature_workout.py `
  --db-path E:\jravan\jravan_phase2_workout_feature_test.db `
  --race-id 2026070503020409

python scripts\run_article_generation_save.py `
  --db-path E:\jravan\jravan_phase2_workout_feature_test.db `
  --prediction-run-id prediction_v0_1_0_20210101_20260708_20260708105248 `
  --race-id 2026070503020409 `
  --article-generation-run-id article_v0_1_0_2026070503020409_workoutcheck

python scripts\preview_saved_article.py `
  --db-path E:\jravan\jravan_phase2_workout_feature_test.db `
  --article-id article_2026070503020409_73c7f7b2
```

Checkpoints:
- `ArticleInput.marked_horses[].workout_supplement` is present when workout confidence is sufficient.
- The saved article body includes workout supplements for major marks.
- Prediction strength scoring itself is unchanged.
## 13. Manual Notes Added 2026-07-09

- When article preview is checked after a workout-integrated save, `--article-id` is the most reliable lookup.
- Workout supplements are optional. They appear only when `runner_feature_workout` exists in the same DB and confidence is sufficient.
- Workout supplements do not change Prediction strength scoring in the current phase.

Workout text handling:

- `workout_comment` is internal support material and may be stored for broad horse coverage.
- `workout_supplement` is article-facing display text and should be emitted more selectively.
- `workout_feature_confidence` should be read as workout data completeness, not as the horse's overall win-confidence.

## 14. Related Workout Backfill Plan

If workout coverage needs to be expanded before comparison work, use:

- `docs/operations/workout_backfill_plan.md`

That plan separates:

- `SLOP / WOOD` acquisition
- `runner_feature_workout` coverage build
- main DB merge timing

This manual remains focused on Prediction / Article / Validation execution after the required workout data already exists.
