# Structured Article Format MVP

## 目的

WordPress投稿前の中間形式として、予想記事を構造化JSONとプレビュー用Markdownの両方で生成する。

既存の `TemplateArticleWriter` / Ollama記事生成 / WordPress投稿処理は壊さず、段階追加の新ルートとして扱う。

## 入力

- `prediction_run_id`
- `race_id`
- `agent_id`

現在の確認では、`supervisor_agent_v0` の保存済み予想runを入力にしてサンプル生成した。

## 出力

JSON:

- `race_id`
- `race_date`
- `race_date_iso`
- `racecourse`
- `race_number`
- `race_name`
- `title`
- `predictor_name`
- `grade_badge`
- `race_meta`
- `start_time`
- `surface`
- `distance`
- `track_condition`
- `field_size`
- `race_highlight`
- `confidence`
- `confidence_level`
- `confidence_percent`
- `marks`
- `summary`
- `bets`
- `total_bet_amount`
- `is_pass`
- `pass_reason`
- `entries_data`
- `featured_image_prompt`
- `generation_context`

`entries_data` は WordPress の出走馬カード用データとして扱う。

主な項目:

- `waku`
- `num`
- `symbol`
- `name`
- `jockey`
- `weight`
- `odds`
- `score`
- `speed`
- `stamina`
- `spurt`
- `suitability`
- `jockey_compat`
- `score_breakdown`

`stamina` / `jockey_compat` は現時点では未実装のため `null` を許容する。推測では埋めない。

Markdown:

1. レース基本情報
2. このレースの見どころ
3. 最終予想印
4. 予想の結論
5. 印を付けた馬の根拠
6. 買い目
7. 自信度

## 現在利用できるデータ

Core DB:

- 開催日
- 競馬場
- レース番号
- レース名
- 発走時刻
- 芝/ダート
- 距離
- 馬場状態
- 出走頭数
- 馬番
- 馬名

Prediction:

- 印
- 予想順位
- スコア
- confidence
- Agent別評価情報
- positive / negative reasons

Bet Suggestion:

- 券種
- 組み合わせ
- 参考オッズ状態
- 買い目理由

## 不足または注意が必要な項目

### 馬場状態

一部レースでは `track_condition = 0` のため、記事上は `不明` になる。

これは推測で補完せず、未取得または不明として扱う。

### レースの見どころ

現時点では、以下のルールで簡易生成する。

- 多頭数なら、適性と位置取りを焦点にする
- 上位スコア差が小さい場合は、能力比較が難しいレースとして扱う
- 明確な特徴が薄い場合は、条件適性と馬場を焦点にする

逃げ馬多数、脚質構成、枠順有利不利などの高度な見どころは今後の拡張対象。

### 買い目金額

予算上限は `10,000円 / 1レース`。

ただし、自信度が低い場合は使い切らない。

現在の配分:

- 80以上: 最大10,000円
- 60〜79: 最大7,000円
- 40〜59: 最大3,000円
- 39以下: 見送り

金額は100円単位。

### オッズ

記事公開時点では、前日または当日朝の参考オッズになる可能性がある。

直前オッズ前提の期待値最適化は行わない。

## 実装ファイル

- `src/articles/structured_article_builder.py`
- `src/articles/structured_markdown_writer.py`
- `scripts/generate_structured_article_with_ollama.py`
- `scripts/publish_structured_article_to_wordpress.py`
- `scripts/build_structured_article_preview.py`

## 2026-07-17 更新メモ

`E:\keiba wp\prediction_generation_spec.md` の WordPress 連携仕様に合わせて、構造化JSONと投稿メタを拡張した。

追加・調整した内容:

- `title` / `predictor_name` / `grade_badge` / `race_meta` / `race_date_iso` をJSONへ追加
- `confidence_level` / `confidence_percent` をトップレベルへ追加
- `entries_data` を出走馬カード用に追加
- WordPress meta に `_grade_badge` / `_race_meta` / `_race_date_iso` / `_race_date` / `_confidence_level` / `_confidence_percent` / `_entries_data` を追加
- Ollamaプロンプトで `generation_context` / `entries_data` / `score_breakdown` を明示的に扱うようにした
- キャラクター設定は口調・信条・重視軸として軽く反映し、入力データにない事実は追加しない方針を維持する

確認済みサンプル:

- race_id: `2026071102010911`
- agent_id: `index_character_agent_v0`
- model: `gemma4:31b-cloud`
- 出力: `docs/preview/structured_articles/2026071102010911_index_character_agent_v0_structured_article_ollama.json`
- Markdown: `docs/preview/structured_articles/2026071102010911_index_character_agent_v0_structured_article_ollama.md`

未対応:

- `stamina` / `jockey_compat` の実特徴量化
- アイキャッチ画像の実生成・WordPress添付
- 買い目の期待値最適化
- キャラクターごとの文章品質チューニング

## サンプル生成

```powershell
python scripts/build_structured_article_preview.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --prediction-run-id supervisor_v0_1_1_20260101_20260708_20260713 `
  --agent-id supervisor_agent_v0 `
  --race-id 2026070502010811 `
  --race-id 2026070503020411 `
  --race-id 2026070510020411 `
  --output-dir docs\preview\structured_articles `
  --max-budget-yen 10000
```

## サンプル出力

- `docs/preview/structured_articles/2026070502010811_structured_article.json`
- `docs/preview/structured_articles/2026070502010811_structured_article.md`
- `docs/preview/structured_articles/2026070503020411_structured_article.json`
- `docs/preview/structured_articles/2026070503020411_structured_article.md`
- `docs/preview/structured_articles/2026070510020411_structured_article.json`
- `docs/preview/structured_articles/2026070510020411_structured_article.md`

## 次の課題

- 脚質構成を使った見どころ生成
- 買い目ロジックの精査
- オッズ取得券種の拡張
- Ollamaプロンプトへの新JSON形式接続
- WordPress投稿前の最終Markdown整形
## 2026-07-24 WordPress REST仕様更新

WordPress側の新しい投稿仕様は、以下を正とする。

- Reference: `docs/reference/rest-race-prediction-spec.md`
- Codex-side design: `docs/design/articles/race_prediction_rest_publish_design.md`

重要な変更点:

- 新しい投稿タイプは `race_prediction`。
- 新規REST投稿では、旧 `keiba_prediction` 用metaを使わない。
- WordPress frontendが読む正本は `_aikl_*` meta。
- `_aikl_race_picks_json` / `_aikl_race_results_json` / `_aikl_race_bets_json` はREST上ではJSON配列ではなくJSON文字列として送る。
- `_aikl_linked_character_id` は必須扱いにする。
- WordPressの `status` と `_aikl_race_status` は別物として扱う。

既存の structured article JSON は、記事生成・プレビュー用の内部中間形式として維持する。
WordPress投稿時に、CMS publish layerで `_aikl_*` metaへ変換する。

既存実装との差分:

- `scripts/publish_structured_article_to_wordpress.py` は現在 `keiba_prediction` と旧metaを前提にしている。
- 新仕様対応では、`race_prediction` 用のpayload builderを追加する。
- 旧 `marks_json` / `bets_json` / `structured_payload_json` は新規投稿では使わない。
- 旧CPT投稿は、必要な場合のみlegacy/debug扱いで残す。
