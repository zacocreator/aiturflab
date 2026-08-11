# Character Prediction / Article Flow

更新日: 2026-07-25

この文書は、出馬表取得後に予想を生成し、記事 JSON / Markdown を作り、WordPress の `race_prediction` 投稿へ渡すまでの現行フローをまとめる。

## 1. 基本方針

正式な記事用の印は、Score Agent ではなく Character Agent 以降で出す。

Score Agent は専門スコアを保存する層であり、記事公開用の最終判断ではない。記事化・公開・検証で主に使うのは、Character Agent または Supervisor Character Agent の `prediction_run_id` である。

現行の基本フロー:

```text
racecard_snapshots / racecard_entries
  -> odds_snapshots（任意。WINのみ使用）
  -> Score Agents
  -> Character Agent または LLM Character Agent
  -> Structured Article JSON / Markdown
  -> race_prediction REST payload
  -> WordPress draft
```

## 2. 入力データ

主な入力:

- `racecard_snapshots`: 出馬表 snapshot
- `racecard_entries`: 出走馬、馬番、騎手、枠、斤量など
- `races`: レース基本情報
- Feature 系テーブル:
  - `runner_feature_time_index`
  - `runner_feature_condition`
  - `runner_feature_pace`
  - `runner_feature_pedigree`
  - `runner_feature_workout`
- `odds_snapshots`: 予想時点オッズ。現状は `WIN` を `index_agent_v0` の popularity / value logic に使う

通常は同じ SQLite DB を `--racecard-db-path` と `--feature-db-path` の両方に指定する。

標準 DB:

```text
E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db
```

## 3. Score Agent Run

出馬表ベースの正式予想では、まず5つの専門 Score Agent を同一 `prediction_run_id` に保存する。

保存される Agent:

- `index_agent_v0`
- `pace_agent_v0`
- `condition_agent_v0`
- `pedigree_agent_v0`
- `workout_agent_v0`

単一レース:

```powershell
python E:\keiba-media-platform\scripts\run_racecard_prediction_save.py `
  --racecard-db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --feature-db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --race-id <race_id> `
  --prediction-run-id <score_prediction_run_id>
```

日付範囲:

```powershell
python E:\keiba-media-platform\scripts\run_racecard_prediction_save.py `
  --racecard-db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --feature-db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --start-date 2026-07-25 `
  --end-date 2026-07-25 `
  --prediction-run-id <score_prediction_run_id>
```

保存先:

- `prediction_runs`
  - `run_mode = racecard_formal_prediction`
  - `prediction_version = racecard_prediction_v0.1.0`
- `agent_scores`
- `agent_predictions`

## 4. 予想生成後の成果物

Score Agent run 後に人間が確認するもの:

### 4.1 コンソール出力

`run_racecard_prediction_save.py` は JSON summary を出力する。

確認ポイント:

- `prediction_run_id`: 次工程に渡す Score Agent run ID
- `race_count`: 対象レース数
- `error_count`: 0であること
- `agent_scores_count`: 出走頭数 x 5 Agent に近いこと
- `agent_predictions_count`: 出走頭数 x 5 Agent に近いこと
- `agent_counts`: 5 Agent が同数に近いこと
- `mark_counts`: Score Agent 側の仮印分布
- `race_ids`: 対象レースが想定通りか

確認用メモの例:

```text
Score Agent run
- prediction_run_id: racecard_prediction_20260725_all
- 対象: 2026-07-25 札幌/新潟/中京
- race_count: 36
- error_count: 0
- agent_scores_count: 5 Agent分あり
- 注意: odds_snapshots 未取得の race は value logic が弱い
```

### 4.2 DB上の保存物

人間が把握すべき保存物:

```text
prediction_runs
  prediction_run_id = <score_prediction_run_id>

agent_scores
  prediction_run_id = <score_prediction_run_id>
  agent_id in (
    index_agent_v0,
    pace_agent_v0,
    condition_agent_v0,
    pedigree_agent_v0,
    workout_agent_v0
  )

agent_predictions
  prediction_run_id = <score_prediction_run_id>
  agent_id in same 5 agents
```

Score Agent の `mark` は記事用の正式印ではなく、専門軸ごとの仮評価として扱う。

## 5. Character Agent Run

Score Agent run を入力にして、キャラクター予想を保存する。

ルールベース Character Agent:

```powershell
python E:\keiba-media-platform\scripts\run_character_agent_v0.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --agent-id index_character_agent_v0 `
  --source-prediction-run-id <score_prediction_run_id> `
  --race-id <race_id> `
  --prediction-run-id <character_prediction_run_id> `
  --save
```

利用可能なルールベース Character Agent:

- `index_character_agent_v0`
- `pace_character_agent_v0`
- `condition_character_agent_v0`
- `pedigree_character_agent_v0`
- `workout_character_agent_v0`

## 6. LLM Character Agent Run

MVPの本線候補は、指数担当の LLM Character Agent である。

Agent ID:

```text
index_llm_character_agent_v0
```

この Agent は、Core DB の生データや未取得の事実を LLM に渡さない。Score Agent の出力だけを入力にし、印・順位・理由を JSON で返す。

Preview:

```powershell
python E:\keiba-media-platform\scripts\run_llm_character_agent_v0.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --source-prediction-run-id <score_prediction_run_id> `
  --race-id <race_id> `
  --character index `
  --model gemma4:31b-cloud `
  --output-json E:\keiba-media-platform\docs\preview\llm_index_character_preview_<race_id>.json
```

Save:

```powershell
python E:\keiba-media-platform\scripts\run_llm_character_agent_v0.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --source-prediction-run-id <score_prediction_run_id> `
  --race-id <race_id> `
  --prediction-run-id <llm_character_prediction_run_id> `
  --character index `
  --model gemma4:31b-cloud `
  --save `
  --output-json E:\keiba-media-platform\docs\preview\llm_index_character_save_<race_id>.json
```

LLM 設定は `config/local.wordpress.json` の `Ollama` セクションを読む。コマンド引数で `--model`, `--ollama-base-url`, `--temperature` を上書きできる。

## 7. Character 予想生成後の成果物

Character Agent / LLM Character Agent 後に人間が確認するもの:

### 7.1 コンソール出力

確認ポイント:

- `agent_id`: 記事に使う Agent ID
- `prediction_run_id`: 記事生成に渡す Character run ID
- `source_prediction_run_id`: 元の Score Agent run ID
- `race_id`: 対象レース
- `validation_warnings`: LLM 出力補正や除外がないか
- `summary.prediction_count`: 印が付いた頭数
- `summary.mark_counts`: 印数が制約通りか
- `saved_counts`: `agent_scores` / `agent_predictions` の保存数

LLM の印制約:

```text
◎: 最大1頭
○: 最大1頭
▲: 最大1頭
△: 最大3頭
☆: 最大1頭
```

### 7.2 Preview / Save JSON

`--output-json` を指定した場合、人間確認用の JSON が保存される。

主な確認箇所:

- `input.race`: レース情報
- `input.runners`: LLM に渡した各馬の Score Agent 入力
- `llm_output.predictions`: LLM が返した印・順位・理由
- `validation_warnings`: JSON schema / mark limit / horse_id 補正など
- `summary.predictions`: 人間がざっと見るための短い一覧

確認用メモの例:

```text
Character prediction
- agent_id: index_llm_character_agent_v0
- prediction_run_id: index_llm_character_agent_v0_20260725_all_<race_id>
- source_prediction_run_id: racecard_prediction_20260725_all
- ◎: 1頭 / ○: 1頭 / ▲: 1頭 / △: 3頭以内 / ☆: 1頭以内
- validation_warnings: なし
- 記事化対象: この prediction_run_id を使う
```

## 8. Supervisor Character Run

複数のルールベース Character Agent を統括する場合に使う。

```powershell
python E:\keiba-media-platform\scripts\run_supervisor_character_agent_v0.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --race-id <race_id> `
  --character-run index_character_agent_v0=<index_character_prediction_run_id> `
  --character-run pace_character_agent_v0=<pace_character_prediction_run_id> `
  --character-run condition_character_agent_v0=<condition_character_prediction_run_id> `
  --character-run pedigree_character_agent_v0=<pedigree_character_prediction_run_id> `
  --character-run workout_character_agent_v0=<workout_character_prediction_run_id> `
  --prediction-run-id <supervisor_character_prediction_run_id> `
  --save
```

`index_llm_character_agent_v0` を本線にする運用では、Supervisor を必須にしない。

## 9. 記事生成依頼時の依頼内容

記事生成を依頼するときは、以下を1セットで渡す。

必須:

- `db_path`
- `prediction_run_id`
- `race_id`
- `agent_id`
- 出力先
- 目的: preview / WordPress draft / published draft 更新

推奨:

- `source_prediction_run_id`
- どの予想を記事化するか
  - `index_llm_character_agent_v0`
  - `index_character_agent_v0`
  - `supervisor_character_agent_v0`
- 最大予算
- 投稿ステータス
- WordPress 更新対象がある場合は `--update-existing` を使うか

依頼テンプレート:

```text
以下の予想を記事化してください。

DB:
E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db

予想 run:
<character_prediction_run_id>

元の Score Agent run:
<score_prediction_run_id>

対象 race_id:
<race_id>

記事に使う agent_id:
index_llm_character_agent_v0

出力:
structured article JSON と Markdown を docs\preview\structured_articles に作成

確認したいこと:
- 印の一覧
- 本命と相手の理由
- 買い目と合計金額
- is_pass の有無
- WordPress 投稿前に問題がないか
```

## 10. Structured Article 生成

Character run を入力にして、構造化記事 JSON と Markdown を生成する。

```powershell
python E:\keiba-media-platform\scripts\build_structured_article_preview.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --prediction-run-id <character_prediction_run_id> `
  --race-id <race_id> `
  --agent-id index_llm_character_agent_v0 `
  --include-agent-id-in-filename
```

出力先の既定値:

```text
E:\keiba-media-platform\docs\preview\structured_articles
```

出力ファイル:

```text
<race_id>_<agent_id>_structured_article.json
<race_id>_<agent_id>_structured_article.md
```

## 11. 記事生成後の成果物

記事生成後に人間が見る成果物:

### 11.1 Structured Article JSON

主な確認箇所:

- `race_id`
- `race_date`
- `racecourse`
- `race_number`
- `race_name`
- `predictor_name`
- `confidence`
- `marks`
- `summary`
- `bets`
- `total_bet_amount`
- `is_pass`
- `pass_reason`
- `entries_data`
- `metadata.prediction_run_id`
- `metadata.agent_id`

確認用メモの例:

```text
Structured Article JSON
- race_id: 2026072501010101
- agent_id: index_llm_character_agent_v0
- predictor_name: 指数担当キャラクター
- confidence: 中
- is_pass: false
- marks: ◎/○/▲/△/☆
- total_bet_amount: 10000
- 注意: odds_note を記事内または meta に残す
```

### 11.2 Markdown

Markdown は人間が読む記事本文のプレビューである。

確認ポイント:

- レース名・開催場・R番号が合っているか
- 本命馬と印が JSON と一致しているか
- 理由が入力データにない事実を作っていないか
- 過度な断定になっていないか
- 買い目と金額が JSON と一致しているか
- 見送りの場合、`is_pass` と本文が矛盾していないか

### 11.3 人間向けサマリー

記事レビュー時は、JSON / Markdown とは別に以下の形で残すと確認しやすい。

```text
記事生成結果
- JSON: E:\keiba-media-platform\docs\preview\structured_articles\<race_id>_<agent_id>_structured_article.json
- Markdown: E:\keiba-media-platform\docs\preview\structured_articles\<race_id>_<agent_id>_structured_article.md
- prediction_run_id: <character_prediction_run_id>
- agent_id: <agent_id>
- 本命: <馬番> <馬名>
- 相手: <馬番> <馬名>, <馬番> <馬名>
- 買い目合計: <amount>円
- is_pass: true/false
- WordPress投稿可否: 可 / 要修正
- 修正理由: <あれば記載>
```

## 12. WordPress Draft 投稿

Structured Article JSON / Markdown を `race_prediction` REST payload に変換し、WordPress に下書き投稿する。

Dry run:

```powershell
python E:\keiba-media-platform\scripts\publish_race_prediction_to_wordpress.py `
  --config-path E:\keiba-media-platform\config\local.wordpress.json `
  --json-path E:\keiba-media-platform\docs\preview\structured_articles\<race_id>_index_llm_character_agent_v0_structured_article.json `
  --markdown-path E:\keiba-media-platform\docs\preview\structured_articles\<race_id>_index_llm_character_agent_v0_structured_article.md `
  --dry-run `
  --output-path E:\keiba-media-platform\docs\preview\structured_articles\race_prediction_payload_dry_run_<race_id>.json
```

投稿または更新:

```powershell
python E:\keiba-media-platform\scripts\publish_race_prediction_to_wordpress.py `
  --config-path E:\keiba-media-platform\config\local.wordpress.json `
  --json-path E:\keiba-media-platform\docs\preview\structured_articles\<race_id>_index_llm_character_agent_v0_structured_article.json `
  --markdown-path E:\keiba-media-platform\docs\preview\structured_articles\<race_id>_index_llm_character_agent_v0_structured_article.md `
  --status draft `
  --race-status published `
  --update-existing
```

WordPress 設定:

```json
{
  "WordPress": {
    "BaseUrl": "https://example.com",
    "Username": "wordpress-user",
    "ApplicationPassword": "xxxx xxxx xxxx xxxx xxxx xxxx",
    "DefaultStatus": "draft",
    "RestApiBasePath": "/wp-json/wp/v2",
    "PostType": "race_prediction",
    "CharacterIds": {
      "index_llm_character_agent_v0": 8,
      "index_character_agent_v0": 8,
      "index_character": 8,
      "pace_character_agent_v0": 12,
      "pedigree_character_agent_v0": 13,
      "workout_character_agent_v0": 14,
      "condition_character_agent_v0": 15,
      "supervisor_character_agent_v0": 16
    }
  }
}
```

## 13. WordPress 投稿後の成果物

投稿後のコンソール出力で確認するもの:

- `action`: `created` または `updated`
- `post_type`: `race_prediction`
- `wordpress_post_id`
- `wordpress_url`
- `wordpress_status`: 通常は `draft`
- `slug`: `<race_id>-<agent_id>`
- `linked_character_id`

確認用メモの例:

```text
WordPress draft
- action: updated
- post_type: race_prediction
- post_id: 86
- status: draft
- slug: 2026072501010101-index_llm_character_agent_v0
- linked_character_id: 8
- url: <WordPress URL>
```

## 14. 既知の注意点

- `docs/operations/race_prediction_rest_publish.md` と `docs/operations/wordpress_race_prediction_known_issues_20260725.md` も参照する。
- WordPress 側の `race_prediction` REST schema に `meta` property が公開されていない場合、通常投稿は止める。
- `--skip-schema-check` はデバッグ用途のみ。`_aikl_*` meta 保存は保証されない。
- `_aikl_race_commentary` など一部 meta の文字化け・更新問題は WordPress 側の実装確認が必要。
- `CharacterIds` が実サイトの `character` 投稿 ID と一致していることを投稿前に確認する。
- オッズは取得時点の snapshot であり、最終オッズとは別物として扱う。
- Score Agent の出力だけを直接公開記事に使わない。

## 15. 最短運用手順

1. 出馬表と必要ならオッズを取得する。
2. `run_racecard_prediction_save.py` で Score Agent run を保存する。
3. `run_llm_character_agent_v0.py --save` で `index_llm_character_agent_v0` run を保存する。
4. `build_structured_article_preview.py` で JSON / Markdown を生成する。
5. JSON / Markdown を人間が確認する。
6. `publish_race_prediction_to_wordpress.py --dry-run` で payload を確認する。
7. 問題がなければ `--update-existing` を付けて WordPress draft を作成または更新する。
