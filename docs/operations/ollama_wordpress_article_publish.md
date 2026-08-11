# Ollama / WordPress 記事投稿MVP手順

## 目的

保存済み Prediction / Article input をもとに、ローカル Ollama で記事本文を生成し、WordPress に下書き投稿する。

MVP では以下を優先する。

- まず下書き投稿まで通す
- 記事本文は Ollama 生成だが、入力素材は保存済み Prediction に限定する
- WordPress 投稿後も `article_id` / `article_generation_run_id` / `race_id` / `prediction_run_id` を追跡できるようにする
- 自動公開はしない

## 前提

- Ollama がローカルで起動している
- 使用モデルが pull 済み
- WordPress の Application Password が発行済み
- 投稿は `draft` を基本にする

## 設定ファイル

サンプル:

```text
config/wordpress.example.json
```

実運用:

```text
config/local.wordpress.json
```

`config/local.*.json` は `.gitignore` 対象なので、WordPress のユーザー名や Application Password は Git 管理しない。

設定例:

```json
{
  "Ollama": {
    "BaseUrl": "http://localhost:11434",
    "Model": "llama3.1:8b",
    "Temperature": 0.3,
    "TimeoutSeconds": 120
  },
  "WordPress": {
    "BaseUrl": "https://example.com",
    "Username": "wordpress-user",
    "ApplicationPassword": "xxxx xxxx xxxx xxxx xxxx xxxx",
    "DefaultStatus": "draft",
    "DefaultCategories": [],
    "DefaultTags": [],
    "TimeoutSeconds": 60,
    "InsecureSkipTlsVerify": false,
    "RestApiBasePath": "/wp-json/wp/v2"
  }
}
```

`zaco-creator.club` では通常の `/wp-json/wp/v2` が 404 になり、以下の REST path で疎通した。

```json
{
  "RestApiBasePath": "/index.php?rest_route=/wp/v2"
}
```

ローカル Python の証明書ストアで TLS 検証に失敗する場合のみ、MVP検証用として以下を使う。

```json
{
  "InsecureSkipTlsVerify": true
}
```

本番運用では、サーバー証明書チェーンまたはローカルCA設定を確認し、可能なら `false` に戻す。

## DB追跡

WordPress 投稿履歴は `article_cms_posts` に保存する。

主な項目:

- `article_id`
- `article_generation_run_id`
- `cms_provider`
- `cms_post_id`
- `cms_url`
- `cms_status`
- `request_payload_json`
- `response_json`
- `error_message`

記事本文そのものは既存の `articles.body_markdown` に保存する。

## Step 1: Ollama プロンプト dry-run

```powershell
$env:PYTHONIOENCODING='utf-8'
python scripts/run_ollama_article_generation_save.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --config-path config/local.wordpress.json `
  --prediction-run-id supervisor_v0_1_1_20260101_20260708_20260713 `
  --race-id 2026061409030411 `
  --agent-id supervisor_agent_v0 `
  --dry-run
```

確認すること:

- Ollama の `base_url` / `model` が意図通りか
- プロンプトに race / prediction_run_id / 印 / 根拠が入っているか
- 調教補足が調教Agent以外に混ざっていないか

## Step 2: Ollama 生成本文を保存

```powershell
$env:PYTHONIOENCODING='utf-8'
python scripts/run_ollama_article_generation_save.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --config-path config/local.wordpress.json `
  --prediction-run-id supervisor_v0_1_1_20260101_20260708_20260713 `
  --race-id 2026061409030411 `
  --agent-id supervisor_agent_v0
```

成功すると以下が表示される。

- `article_generation_run_id`
- `article_id`
- `title`
- `summary`

この時点では WordPress には投稿しない。SQLite の `articles` に draft として保存される。

## Step 3: 保存済み記事を確認

```powershell
$env:PYTHONIOENCODING='utf-8'
python scripts/preview_saved_article.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --article-generation-run-id <article_generation_run_id>
```

確認すること:

- `body_markdown` が自然な本文になっているか
- 的中保証や断定表現が入っていないか
- 買い目が勝手に生成されていないか
- race_id / prediction_run_id が正しいか

## Step 4: WordPress 投稿 dry-run

```powershell
$env:PYTHONIOENCODING='utf-8'
python scripts/publish_article_to_wordpress.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --config-path config/local.wordpress.json `
  --article-generation-run-id <article_generation_run_id> `
  --dry-run
```

確認すること:

- `status` が `draft` になっているか
- `title` が意図通りか
- `content` が WordPress 向けHTMLになっているか
- `slug` が意図通りか

## Step 5: WordPress 下書き投稿

```powershell
$env:PYTHONIOENCODING='utf-8'
python scripts/publish_article_to_wordpress.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --config-path config/local.wordpress.json `
  --article-generation-run-id <article_generation_run_id> `
  --status draft
```

成功すると以下が表示される。

- `article_cms_post_id`
- `article_id`
- `wordpress_post_id`
- `wordpress_url`
- `wordpress_status`

投稿履歴は `article_cms_posts` に保存される。

## Step 6: 投稿履歴の確認

```powershell
$env:PYTHONIOENCODING='utf-8'
python scripts/list_runs.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --type cms `
  --latest
```

race_id で絞る場合:

```powershell
$env:PYTHONIOENCODING='utf-8'
python scripts/list_runs.py `
  --db-path E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db `
  --type cms `
  --race-id 2026061409030411
```

## 実投稿ログ

### 2026-07-13 宝塚記念テスト投稿

- 対象DB: `E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db`
- race_id: `2026061409030411`
- prediction_run_id: `supervisor_v0_1_1_20260101_20260708_20260713`
- article_generation_run_id: `article_v0_1_0_2026061409030411_20260713072359`
- article_id: `article_2026061409030411_a5406a38`
- Ollama model: `gemma4:31b-cloud`
- WordPress post id: `91`
- WordPress status: `draft`
- WordPress URL: `https://zaco-creator.club/?p=91`
- cms tracking id: `wordpress_article_2026061409030411_a5406a38_c3a16eec`

確認事項:

- SQLite `articles` に Ollama 生成本文を保存できた
- `article_cms_posts` に WordPress 投稿履歴を保存できた
- 投稿は `draft` で作成された
- `/wp-json/wp/v2/posts` では 404
- `/index.php?rest_route=/wp/v2/posts` で投稿成功
- ローカル環境では TLS 検証回避が必要だった

### 2026-07-13 プロンプト改善メモ

Ollama 記事生成プロンプトをMVP向けに調整した。

改善内容:

- ◎不在時は `中心候補` / `上位候補` として扱う
- `surface` / `track_condition` のコード値をそのまま本文に出さず、人間向け表記へ変換する
- 例: `Hanshin 17 2200m / track_condition 3` ではなく `阪神 芝2200m / 馬場 重`
- Agent別の見方では、指数・条件・展開・血統・調教を一括りにしない
- 専門Agentのスコアが低い場合でも「馬が弱い」「低評価」と断定せず、「この観点では強調材料にならない」「材料は弱め」と表現する
- 調教Agentは能力評価ではなく、調教材料の充足度・順調度の補助評価として扱う

生成確認:

- article_generation_run_id: `article_v0_1_0_2026061409030411_20260713074602`
- article_id: `article_2026061409030411_3b3fe048`
- article_version: `article_ollama_v0.1.1`
- WordPress へは未投稿

確認できた改善:

- `馬場状態は「3」` は出なくなった
- レース条件は `阪神 芝2200m / 馬場：重` として出た
- `中心候補の理由` セクションが生成された
- Agent別見解が馬ごと・Agentごとに分かれた

追加制約後の `article_ollama_v0.1.2` 再生成は、Ollama Cloud 側の HTTP 500 で未完了。
dry-run prompt は以下に保存済み。

```text
data/tmp/ollama_article_prompt_v012_dry_run.json
```

## Application Password の再発行と差し替え

この手順では WordPress の通常ログインパスワードは使わない。

1. WordPress管理画面にログイン
2. `ユーザー` → `プロフィール`
3. `アプリケーションパスワード`
4. 既存の `keiba-media-platform` 用パスワードを削除、または新規発行
5. `config/local.wordpress.json` の `ApplicationPassword` だけ差し替える
6. `scripts/publish_article_to_wordpress.py --dry-run` で payload を確認
7. `--status draft` で下書き投稿を確認

`config/local.wordpress.json` は `.gitignore` 対象なので Git 管理しない。

## MVPでやらないこと

- WordPress 自動公開
- 予約投稿
- 画像生成 / アイキャッチ設定
- ブロックエディタ専用の高度なHTML生成
- SEO title / description の最適化
- カテゴリ / タグの自動推定
- LLMによる買い目生成

## 注意点

- Ollama 生成本文は必ず下書き確認する
- WordPress の Application Password は `config/local.wordpress.json` のみに置く
- `article_cms_posts` は投稿結果の追跡用であり、本文の正本は `articles.body_markdown`
- 文字化けする場合は PowerShell で `$env:PYTHONIOENCODING='utf-8'` を設定する
# 注意: WordPress投稿先の新仕様

2026-07-24以降、WordPress側の新しい投稿仕様では `race_prediction` 投稿タイプと `_aikl_*` metaを正とします。

このドキュメントには旧 `keiba_prediction` / 旧meta前提の記述が残っています。
新規投稿実装・運用では以下を優先してください。

- `docs/reference/rest-race-prediction-spec.md`
- `docs/design/articles/race_prediction_rest_publish_design.md`
- `docs/operations/race_prediction_rest_publish.md`

Ollamaによる本文生成そのものは引き続き利用できますが、WordPress REST送信payloadは新仕様へ変換してから投稿します。
