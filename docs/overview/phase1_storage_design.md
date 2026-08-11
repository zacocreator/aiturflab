# Phase 1 Storage Design

## 1. 目的

Phase 1 では、Prediction / Article / Validation を**比較可能な保存基盤**として整備する。

この段階の目的は、機能を増やすことではなく、すでに動いている MVP の流れを run 単位で保存し、後から追跡・比較・再実行できるようにすることである。

対象は以下。

- Prediction の既存保存基盤の確認と最小補強
- Article の保存基盤追加
- Validation の最小保存基盤追加

この段階では、まだ以下は行わない。

- Validation の重い集計テーブル一式
- Validation review note の本格運用
- CMS 連携
- 複数 Agent の本実装
- Workout / Condition / Pedigree / Pace の Feature 追加

---

## 2. Phase 1 の基本方針

Phase 1 は「保存・比較・再現の器」に絞る。

設計方針:

- 既存の `Prediction Agent v0` をそのまま run 単位で残せるようにする
- 記事生成はテンプレート記事を DB に保存できるようにする
- Validation は最小限の run / race / horse 単位に絞る
- 複数 Agent 化はまだ行わないが、後から追加できる schema にしておく
- `index_agent_v0` を最初の 1 本目の Agent として固定し、将来 `workout_agent_v0` などを追加できるようにする

---

## 3. Phase 1 で対象にするテーブル

### 3.1 Prediction

既存テーブルをそのまま利用する。

- `prediction_runs`
- `prediction_agents`
- `agent_scores`
- `agent_predictions`

責務の切り分け:

- `agent_scores`
  - horse 単位の score/rank 保存テーブル
  - 1行は `prediction_run_id + race_id + horse_id + agent_id` に対応する
  - 主に score 比較、順位比較、Validation 用の数値参照元として使う
- `agent_predictions`
  - horse 単位の印・理由・説明保存テーブル
  - 1行は `prediction_run_id + race_id + horse_id + agent_id` に対応する
  - 主に記事生成、説明表示、Validation 用の解釈情報参照元として使う

補足:

- race 単位の実行履歴は `prediction_runs` が持つ
- `agent_scores` と `agent_predictions` はどちらも race 単位ではなく horse 単位の保存テーブルである

### 3.2 Article

新規追加対象:

- `article_generation_runs`
- `articles`
- `article_sections`

### 3.3 Validation

新規追加対象:

- `validation_runs`
- `validation_race_results`
- `validation_horse_results`

### 3.4 後回しにするテーブル

Phase 1 では追加しない。

- `validation_summary_stats`
- `validation_review_notes`
- `agent_validation_results`
- `bet_validation_results`
- `article_sources`
- `article_revisions`
- `article_cms_links`

---

## 4. Prediction 層の扱い

Prediction 層はすでに MVP で保存できているため、Phase 1 では新テーブルは増やさない。

### 4.1 agent_id の扱い

`agent_id` は、将来の `agent_key` として使う。

例:

- `index_agent_v0`
- `workout_agent_v0`
- `condition_agent_v0`
- `pedigree_agent_v0`

### 4.2 prediction_version の扱い

`prediction_version` は、その Agent ロジックの version として使う。

例:

- `prediction_v0.1.0`
- `prediction_v0.2.0`

### 4.3 metadata_json の扱い

`agent_predictions.metadata_json` は、Validation と Article の数値参照元として継続利用する。

現時点で格納している代表項目:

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

### 4.4 Phase 1 で Prediction に対してやること

- `prediction_agents` の seed を明確化する
- `agent_id` を stable key として使う方針を明文化する
- `prediction_version` を Agent logic version として扱う方針を明文化する

---

## 5. Article 保存基盤の設計

## 5.1 article_generation_runs

役割:

- どの `prediction_run_id` と `race_id` から記事生成を行ったかを記録する
- 実行履歴と失敗時の状態を追跡する

想定 DDL:

```sql
CREATE TABLE IF NOT EXISTS article_generation_runs (
  article_generation_run_id TEXT PRIMARY KEY,
  race_id TEXT NOT NULL,
  prediction_run_id TEXT NOT NULL,
  article_type TEXT NOT NULL,
  article_version TEXT NOT NULL,
  source_prediction_version TEXT NULL,
  source_feature_version TEXT NULL,
  run_mode TEXT NULL,
  status TEXT NOT NULL,
  started_at TEXT NULL,
  finished_at TEXT NULL,
  error_message TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
```

想定 index:

```sql
CREATE INDEX IF NOT EXISTS idx_article_generation_runs_race
  ON article_generation_runs (race_id);

CREATE INDEX IF NOT EXISTS idx_article_generation_runs_prediction_run
  ON article_generation_runs (prediction_run_id);

CREATE INDEX IF NOT EXISTS idx_article_generation_runs_status
  ON article_generation_runs (status);
```

## 5.2 articles

役割:

- 生成された 1 本の記事本文を保存する
- race 単位の記事本文を後から再利用・比較できるようにする

想定 DDL:

```sql
CREATE TABLE IF NOT EXISTS articles (
  article_id TEXT PRIMARY KEY,
  article_generation_run_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  prediction_run_id TEXT NOT NULL,
  article_type TEXT NOT NULL,
  title TEXT NOT NULL,
  summary TEXT NULL,
  body_markdown TEXT NOT NULL,
  status TEXT NOT NULL,
  article_version TEXT NOT NULL,
  source_prediction_version TEXT NULL,
  source_feature_version TEXT NULL,
  generated_at TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
```

想定 index:

```sql
CREATE INDEX IF NOT EXISTS idx_articles_race
  ON articles (race_id);

CREATE INDEX IF NOT EXISTS idx_articles_prediction_run
  ON articles (prediction_run_id);

CREATE INDEX IF NOT EXISTS idx_articles_status
  ON articles (status);

CREATE INDEX IF NOT EXISTS idx_articles_generation_run
  ON articles (article_generation_run_id);
```

## 5.3 article_sections

役割:

- 記事本文を section 単位で保存する
- 将来のテンプレート差し替え、LLM 化、CMS 変換の足場にする

想定 DDL:

```sql
CREATE TABLE IF NOT EXISTS article_sections (
  article_section_id TEXT PRIMARY KEY,
  article_id TEXT NOT NULL,
  section_order INTEGER NOT NULL,
  section_type TEXT NOT NULL,
  heading TEXT NULL,
  content_markdown TEXT NOT NULL,
  source_agent_id TEXT NULL,
  source_horse_id TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
```

想定 index:

```sql
CREATE INDEX IF NOT EXISTS idx_article_sections_article_order
  ON article_sections (article_id, section_order);

CREATE INDEX IF NOT EXISTS idx_article_sections_type
  ON article_sections (section_type);
```

## 5.4 article_type

Phase 1 で使う article_type は最小限にする。

- `agent_prediction`

## 5.5 status の分離

`article_generation_runs.status` と `articles.status` は責務を分ける。

### generation run status

- `running`
- `succeeded`
- `failed`

失敗管理は run 側で行う。

### article status

- `draft`
- `archived`

記事本体に `failed` は持たせない。

## 5.6 Markdown カラム名

記事本文と section 本文は Markdown 保存であることをカラム名で明示する。

- `articles.body_markdown`
- `article_sections.content_markdown`

---

## 6. Validation 保存基盤の設計

## 6.1 validation_runs

役割:

- どの `prediction_run_id` をどの validation rule で検証したかを記録する
- 実行履歴と失敗時の状態を追跡する

想定 DDL:

```sql
CREATE TABLE IF NOT EXISTS validation_runs (
  validation_run_id TEXT PRIMARY KEY,
  prediction_run_id TEXT NOT NULL,
  validation_version TEXT NOT NULL,
  target_prediction_version TEXT NULL,
  target_feature_version TEXT NULL,
  run_mode TEXT NULL,
  status TEXT NOT NULL,
  started_at TEXT NULL,
  finished_at TEXT NULL,
  error_message TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
```

想定 index:

```sql
CREATE INDEX IF NOT EXISTS idx_validation_runs_prediction_run
  ON validation_runs (prediction_run_id);

CREATE INDEX IF NOT EXISTS idx_validation_runs_status
  ON validation_runs (status);
```

## 6.2 validation_race_results

役割:

- レース単位の検証結果を保存する
- MVP では `index_agent_v0` の top pick と印成績を持てればよい

想定 DDL:

```sql
CREATE TABLE IF NOT EXISTS validation_race_results (
  validation_run_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  prediction_run_id TEXT NOT NULL,
  agent_id TEXT NOT NULL,
  top_pick_horse_id TEXT NULL,
  top_pick_finish_position INTEGER NULL,
  top_pick_hit_win INTEGER NULL,
  top_pick_hit_place INTEGER NULL,
  marks_hit_summary TEXT NULL,
  total_stake INTEGER NULL,
  total_payout INTEGER NULL,
  return_rate REAL NULL,
  result_summary TEXT NULL,
  validation_comment TEXT NULL,
  validation_version TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (validation_run_id, race_id, agent_id)
);
```

想定 index:

```sql
CREATE INDEX IF NOT EXISTS idx_validation_race_results_race
  ON validation_race_results (race_id);

CREATE INDEX IF NOT EXISTS idx_validation_race_results_prediction_run
  ON validation_race_results (prediction_run_id);

CREATE INDEX IF NOT EXISTS idx_validation_race_results_agent
  ON validation_race_results (agent_id);
```

## 6.3 validation_horse_results

役割:

- 出走馬単位の予想対実績を保存する
- 将来の複数 Agent 比較の基礎テーブルにする

想定 DDL:

```sql
CREATE TABLE IF NOT EXISTS validation_horse_results (
  validation_run_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  prediction_run_id TEXT NOT NULL,
  agent_id TEXT NOT NULL,
  horse_id TEXT NOT NULL,
  mark TEXT NULL,
  predicted_rank INTEGER NULL,
  actual_finish_position INTEGER NULL,
  popularity INTEGER NULL,
  win_odds REAL NULL,
  hit_win INTEGER NULL,
  hit_place INTEGER NULL,
  evaluation_result TEXT NULL,
  validation_version TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (validation_run_id, race_id, agent_id, horse_id)
);
```

想定 index:

```sql
CREATE INDEX IF NOT EXISTS idx_validation_horse_results_race_horse
  ON validation_horse_results (race_id, horse_id);

CREATE INDEX IF NOT EXISTS idx_validation_horse_results_agent
  ON validation_horse_results (agent_id);

CREATE INDEX IF NOT EXISTS idx_validation_horse_results_mark
  ON validation_horse_results (mark);

CREATE INDEX IF NOT EXISTS idx_validation_horse_results_eval
  ON validation_horse_results (evaluation_result);
```

## 6.4 validation status

- `pending`
- `running`
- `succeeded`
- `failed`

## 6.5 validation_version

Phase 1 は以下で固定する。

- `validation_v0.1.0`

## 6.6 evaluation_result の初期ルール

Phase 1 では最小限の判定だけ持つ。

- `correct`
- `missed`
- `overvalued`
- `undervalued`
- `neutral`

初期判定イメージ:

- `correct`
  - `predicted_rank <= 3` かつ `actual_finish_position <= 3`
- `missed`
  - `predicted_rank <= 3` かつ `actual_finish_position > 3`
- `undervalued`
  - `predicted_rank > 3` かつ `actual_finish_position <= 3`
- `overvalued`
  - `predicted_rank = 1` かつ `actual_finish_position >= 8`
- それ以外
  - `neutral`

厳密ルールは Phase 2 以降で見直す。

## 6.7 marks_hit_summary の扱い

`validation_race_results.marks_hit_summary` は JSON 文字列として保存する。

想定する内容例:

```json
{
  "top_pick_win": 0,
  "top_pick_place": 1,
  "marked_horses_in_top3": 2,
  "winner_mark": "△",
  "has_honmei": true,
  "has_value_pick": true
}
```

Phase 1 では専用列を増やしすぎず、race 単位の補助集計は JSON にまとめる。

---

## 7. 実装順の詳細

## 7.1 Step 1: schema モジュール追加

追加想定:

- `src/articles/schema.py`
- `src/validation/schema.py`

内容:

- DDL 文字列
- index DDL
- `ensure_*_schema(connection)` 関数

## 7.2 Step 2: Prediction schema の接続整理

対象:

- `src/agents/prediction/schema.py`
- `prediction_agents` の seed 処理

やること:

- `index_agent_v0` が常に存在するようにする
- `agent_id = stable agent key` という扱いを明文化する
- `prediction_version = agent logic version` という扱いを明文化する

## 7.3 Step 3: Article 保存 service

追加候補:

- `src/articles/article_repository.py`
- または `src/articles/article_writer.py`

責務:

- `ArticleInputBuilder`
- `TemplateArticleWriter`
- 生成した `title / summary / body / sections` の DB 保存

保存フロー:

1. `article_generation_runs` に `running` を記録
2. article input を構築
3. テンプレート本文を生成
4. `articles` に `body_markdown` を保存
5. `article_sections` に `content_markdown` を保存
6. `article_generation_runs` を `succeeded` に更新

## 7.4 Step 4: Article CLI

追加:

- `scripts/run_article_generation_save.py`

入力:

- `db-path`
- `prediction-run-id`
- `race-id`
- `article-type`
- `article-version`

出力:

- `article_generation_run_id`
- `article_id`
- `section_count`

## 7.5 Step 5: Validation 保存 service

追加候補:

- `src/validation/prediction_validator.py`

責務:

- 保存済み `agent_predictions / agent_scores`
- `results / payouts`
を結合して race / horse 単位の結果を作る

保存フロー:

1. `validation_runs` に `running` を記録
2. `validation_race_results` を保存
3. `validation_horse_results` を保存
4. `validation_runs` を `succeeded` に更新

## 7.6 Step 6: Validation CLI

追加:

- `scripts/run_validation_save.py`

入力:

- `db-path`
- `prediction-run-id`
- `validation-version`
- `agent-id` 省略時は `index_agent_v0`

出力:

- `validation_run_id`
- `race_count`
- `horse_count`

## 7.7 Step 7: preview / verify script

追加候補:

- `scripts/preview_saved_article.py`
- `scripts/preview_saved_validation.py`

目的:

- 保存された Article / Validation を DB から再読込して確認する

---

## 8. 再実行方針

## 8.1 Article

Phase 1 では毎回新しい `article_generation_run_id` を発行する。

理由:

- delete + insert より履歴が追いやすい
- 実行失敗時の状態が残る
- 比較がしやすい

## 8.2 Validation

Phase 1 では毎回新しい `validation_run_id` を発行する。

比較単位:

- `prediction_run_id`
- `validation_version`
- `created_at`

---

## 9. Phase 1 の完了条件

以下が満たされれば Phase 1 は完了とみなす。

- `prediction_run_id + race_id` で article を DB 保存できる
- `prediction_run_id` 単位で validation を DB 保存できる
- `index_agent_v0` のみで一通り動く
- 将来 `workout_agent_v0` などを追加しても schema 変更なしで保存できる
- `article_generation_runs` と `validation_runs` で履歴が追える

---

## 10. Phase 1 で明示的に後回しにするもの

- `validation_summary_stats`
- `validation_review_notes`
- `agent_validation_results`
- `bet_validation_results`
- `article_sources`
- `article_revisions`
- `article_cms_links`
- CMS 連携
- 複数 Agent の本実装
- Workout / Condition / Pedigree / Pace の Feature 追加

---

## 11. Phase 1 の次段階

Phase 1 完了後の自然な次作業は以下。

1. `WH / SLOP / WOOD` 取得
2. `runner_feature_workout` 追加
3. Workout を補助材料として使う Agent 追加

つまり、Phase 1 は「保存基盤の整備」、その次が「横展開する最初の Feature 追加」である。
