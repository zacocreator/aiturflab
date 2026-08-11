# Article Database Schema Design

## 1. 目的

本ドキュメントでは、本システムにおける Article Data の物理設計案を定義する。

Article Data は、Prediction Data をもとに Article Generation が生成した記事本文、記事構成、記事メタ情報、CMS連携情報を保存するデータである。

本ドキュメントは、実装前の v0.1 設計案として作成する。

実際の記事テンプレート、WordPress連携方針、公開運用に応じて、後続フェーズで調整する。

---

## 2. 設計方針

Article Database では、以下を基本方針とする。

- Prediction Data と Article Data を分離する
- Article Data は、公開または確認対象となる記事コンテンツとして扱う
- 記事本文だけでなく、記事種別、ステータス、生成元Predictionを追跡する
- 記事セクションを分離して保存できるようにする
- WordPressなどCMS連携に必要な情報を保持できるようにする
- 初期段階では自動公開せず、draft / review として保存する
- 再生成時に古い記事と新しい記事を区別できるようにする
- Article Version を管理する

---

## 3. Article Data の位置づけ

Article Data は、以下の流れの中で Prediction Data の後に生成される。

```text
Core Database
  ↓
Feature Data
  ↓
Prediction Data
  ↓
Article Generation
  ↓
Article Data
  ↓
CMS / Media
```

Article Data は、予想そのものではなく、予想結果を読者向けに整えたコンテンツである。

Article Generation は、Prediction Data の印・スコア・本命・買い目を勝手に変更しない。

---

## 4. 想定テーブル一覧

Article Database では、以下のテーブルを想定する。

| テーブル名 | 内容 |
| --- | --- |
| article_generation_runs | 記事生成処理の実行単位 |
| articles | 記事単位の本文・メタ情報 |
| article_sections | 記事内セクション |
| article_sources | 記事が参照したPrediction / Agent情報 |
| article_cms_links | CMS連携情報 |
| article_revisions | 記事再生成・編集履歴 |

初期実装では、`article_generation_runs`、`articles`、`article_sections` を優先する。

---

## 5. 共通方針

### 5.1 article_version

記事テンプレートや生成ロジックは将来的に変更される可能性がある。

そのため、Article Data には `article_version` を持たせる。

例：

```text
article_v0.1.0
```

### 5.2 source_prediction_version

記事がどの Prediction Version をもとに生成されたか追跡できるようにする。

公開済み記事の根拠をあとから検証するために重要である。

### 5.3 article_status

記事は生成直後に公開しない場合がある。

そのため、記事にはステータスを持たせる。

| ステータス | 意味 |
| --- | --- |
| draft | 下書き |
| review | 確認待ち |
| ready | 公開可能 |
| published | 公開済み |
| archived | 非公開・保管 |
| failed | 生成失敗 |

---

## 6. テーブル定義

## 6.1 article_generation_runs

記事生成処理の実行単位を管理する。

### 主な用途

- 記事生成履歴の追跡
- 再生成管理
- Prediction Runとの紐づけ
- エラー調査

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| article_generation_run_id | TEXT | yes | 記事生成実行ID |
| race_id | TEXT | yes | 対象レースID |
| prediction_run_id | TEXT | no | 元Prediction Run ID |
| article_type | TEXT | yes | 記事種別 |
| article_version | TEXT | yes | Article Version |
| source_prediction_version | TEXT | no | 元Prediction Version |
| source_feature_version | TEXT | no | 元Feature Version |
| run_mode | TEXT | no | manual / batch / scheduled |
| status | TEXT | yes | pending / running / succeeded / failed |
| started_at | DATETIME | no | 開始日時 |
| finished_at | DATETIME | no | 終了日時 |
| error_message | TEXT | no | エラー内容 |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (article_generation_run_id)
```

### 外部キー

```text
race_id -> races.race_id
prediction_run_id -> prediction_runs.prediction_run_id
```

### インデックス案

```text
INDEX (race_id)
INDEX (prediction_run_id)
INDEX (article_type)
INDEX (status)
INDEX (started_at)
```

---

## 6.2 articles

記事単位の本文・メタ情報を保持する。

### 主な用途

- 記事一覧
- 記事本文表示
- CMS連携
- 公開ステータス管理

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| article_id | TEXT | yes | 記事ID |
| article_generation_run_id | TEXT | no | 記事生成実行ID |
| race_id | TEXT | yes | 対象レースID |
| prediction_run_id | TEXT | no | 元Prediction Run ID |
| article_type | TEXT | yes | 記事種別 |
| title | TEXT | yes | 記事タイトル |
| slug | TEXT | no | URL用スラッグ |
| summary | TEXT | no | 要約 |
| body | TEXT | yes | 記事本文 |
| status | TEXT | yes | draft / review / ready / published / archived / failed |
| target_agent_id | TEXT | no | キャラクター別記事の場合のAgent ID |
| article_version | TEXT | yes | Article Version |
| source_prediction_version | TEXT | no | 元Prediction Version |
| source_feature_version | TEXT | no | 元Feature Version |
| generated_at | DATETIME | yes | 生成日時 |
| reviewed_at | DATETIME | no | 確認日時 |
| published_at | DATETIME | no | 公開日時 |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (article_id)
```

### 外部キー

```text
article_generation_run_id -> article_generation_runs.article_generation_run_id
race_id -> races.race_id
prediction_run_id -> prediction_runs.prediction_run_id
target_agent_id -> prediction_agents.agent_id
```

### インデックス案

```text
INDEX (race_id)
INDEX (prediction_run_id)
INDEX (article_type)
INDEX (status)
INDEX (target_agent_id)
INDEX (published_at)
```

---

## 6.3 article_sections

記事内のセクション単位の情報を保持する。

記事本文を分割して保存することで、テンプレート調整や再編集をしやすくする。

### 主な用途

- セクション単位の記事生成
- 見出し管理
- Agentコメントの差し込み
- 記事テンプレートの調整

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| article_section_id | TEXT | yes | セクションID |
| article_id | TEXT | yes | 記事ID |
| section_order | INTEGER | yes | 表示順 |
| section_type | TEXT | yes | lead / race_summary / prediction / pick / bet / summary など |
| heading | TEXT | no | 見出し |
| content | TEXT | yes | セクション本文 |
| source_agent_id | TEXT | no | 元Agent ID |
| source_horse_id | TEXT | no | 関連馬ID |
| source_prediction_run_id | TEXT | no | 元Prediction Run ID |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (article_section_id)
```

### 外部キー

```text
article_id -> articles.article_id
source_agent_id -> prediction_agents.agent_id
source_horse_id -> horses.horse_id
source_prediction_run_id -> prediction_runs.prediction_run_id
```

### インデックス案

```text
INDEX (article_id, section_order)
INDEX (section_type)
INDEX (source_agent_id)
INDEX (source_horse_id)
```

---

## 6.4 article_sources

記事が参照したPrediction / Agent / Horse情報を保持する。

記事本文の根拠追跡用テーブルである。

初期実装では必須ではないが、公開後の説明責任や検証を考えると有用である。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| article_source_id | TEXT | yes | 記事ソースID |
| article_id | TEXT | yes | 記事ID |
| source_type | TEXT | yes | prediction / agent / horse / bet / validation |
| prediction_run_id | TEXT | no | Prediction Run ID |
| agent_id | TEXT | no | Agent ID |
| horse_id | TEXT | no | 馬ID |
| source_note | TEXT | no | 補足 |
| created_at | DATETIME | yes | 作成日時 |

### 主キー

```text
PRIMARY KEY (article_source_id)
```

### インデックス案

```text
INDEX (article_id)
INDEX (source_type)
INDEX (prediction_run_id)
INDEX (agent_id)
INDEX (horse_id)
```

---

## 6.5 article_cms_links

WordPressなど外部CMSとの連携情報を保持する。

### 主な用途

- CMS投稿ID管理
- 公開URL管理
- 同期状態管理
- 再投稿・更新管理

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| article_cms_link_id | TEXT | yes | CMS連携ID |
| article_id | TEXT | yes | 記事ID |
| cms_type | TEXT | yes | wordpress など |
| cms_post_id | TEXT | no | CMS側投稿ID |
| cms_url | TEXT | no | 公開URL |
| cms_status | TEXT | no | draft / published / failed など |
| last_synced_at | DATETIME | no | 最終同期日時 |
| error_message | TEXT | no | エラー内容 |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (article_cms_link_id)
```

### インデックス案

```text
INDEX (article_id)
INDEX (cms_type)
INDEX (cms_post_id)
INDEX (cms_status)
```

---

## 6.6 article_revisions

記事の再生成・編集履歴を保持する。

初期実装では必須ではないが、公開運用が始まった後に重要になる。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| article_revision_id | TEXT | yes | 記事Revision ID |
| article_id | TEXT | yes | 記事ID |
| revision_no | INTEGER | yes | Revision番号 |
| title | TEXT | no | 当時のタイトル |
| body | TEXT | no | 当時の本文 |
| status | TEXT | no | 当時のステータス |
| change_reason | TEXT | no | 変更理由 |
| created_by | TEXT | no | system / human |
| created_at | DATETIME | yes | 作成日時 |

### 主キー

```text
PRIMARY KEY (article_revision_id)
```

### 一意キー案

```text
UNIQUE (article_id, revision_no)
```

---

## 7. article_type 定義

Article Data では、以下の記事種別を扱う。

| article_type | 内容 |
| --- | --- |
| agent_prediction | キャラクター別予想記事 |
| supervisor_prediction | 統括予想記事 |
| comparison | 見解比較記事 |
| focus_horse | 注目馬・穴馬記事 |
| post_race_review | レース後振り返り記事 |
| simple_prediction | 簡易予想記事 |

初期実装では、`supervisor_prediction` と `agent_prediction` を優先する。

---

## 8. section_type 定義

article_sections では、以下のセクション種別を想定する。

| section_type | 内容 |
| --- | --- |
| lead | リード文 |
| race_summary | レース概要 |
| agent_view | Agentの視点 |
| marks | 印一覧 |
| main_pick | 本命馬 |
| notable_pick | 注目馬 |
| hidden_pick | 穴馬 |
| eliminate | 消し馬 |
| bet_suggestion | 買い目案 |
| comparison | 見解比較 |
| review | レース後振り返り |
| summary | まとめ |

---

## 9. Prediction Data との依存関係

Article Data は、主に以下の Prediction Data を参照して生成される。

| Article Data | 主な参照元 |
| --- | --- |
| articles | prediction_runs, supervisor_predictions, agent_predictions |
| article_sections | agent_predictions, supervisor_predictions, bet_suggestions, prediction_comments |
| article_sources | prediction_runs, prediction_agents, horses |
| article_cms_links | articles |

Article Data は Prediction Data の結果を変更しない。

印、スコア、本命馬、買い目案は、Prediction Data に基づいて記事化する。

---

## 10. Validation との関係

レース後振り返り記事では、Validation Data を参照する。

ただし、Validation指標の計算は Article Data の責務ではない。

Article Data は、Validation 結果を読者向けの本文として保存する。

---

## 11. 再生成方針

記事は、同じレース・同じPrediction Runに対して再生成される可能性がある。

再生成時の方針は以下とする。

- 新しい article_generation_run_id を発行する
- 必要に応じて新しい article_id を発行する
- 既存記事を更新する場合は article_revisions に履歴を残す
- 公開済み記事を更新する場合は published_at / CMS連携状態に注意する
- 生成元 prediction_run_id は必ず保持する

---

## 12. 初期実装の優先度

### 12.1 優先度 高

まず実装する。

- article_generation_runs
- articles
- article_sections

### 12.2 優先度 中

次に実装する。

- article_cms_links
- article_sources

### 12.3 優先度 低

将来的に検討する。

- article_revisions

---

## 13. Core Database との依存関係

Article Data は、記事表示のために以下の Core Database を参照する。

| Article Data | 主な参照元 |
| --- | --- |
| articles | races |
| article_sections | horses, races |
| article_sources | horses, races |

Article Data は Raw Data を直接参照しない。

---

## 14. 未確定事項

本ドキュメントは v0.1 の想定設計であり、以下は今後確認・調整する。

- body を Markdown で保存するか HTML で保存するか
- article_sections を必須にするか
- WordPress投稿時にHTMLへ変換するタイミング
- article_revisions を初期実装に含めるか
- CMS連携をどの段階で実装するか
- 記事テンプレートをDB管理するかファイル管理するか
- キャラクター口調の定義をどこに置くか
- 公開済み記事の再生成ルール
- SQLite 前提でよいか、将来的に PostgreSQL へ移行するか

---

## 15. 次に作成するドキュメント

本ドキュメントの次に、以下を作成する。

- validation_schema.md
- time_index_rules.md
- article_templates.md
- wordpress_mapping.md
