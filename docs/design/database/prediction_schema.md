# Prediction Database Schema Design

## 1. 目的

本ドキュメントでは、本システムにおける Prediction Data の物理設計案を定義する。

Prediction Data は、Feature Data を入力として Prediction Agent が生成した予想結果、評価スコア、印、評価理由、統括結果を保存するデータである。

本ドキュメントは、実装前の v0.1 設計案として作成する。

実際の予想ロジック、記事生成方針、検証要件に応じて、後続フェーズで調整する。

---

## 2. 設計方針

Prediction Database では、以下を基本方針とする。

- Feature Data と Prediction Data を分離する
- Prediction Data は、予想エージェントの判断結果として扱う
- Agent ごとの予想結果を保存する
- 統括さんの最終予想を保存する
- スコア、印、順位、評価理由を保存する
- Article Generation で利用できるコメント素材を保存する
- Validation で利用できる形で保存する
- Prediction Version を管理する
- 使用した Feature Version / Feature Run を追跡できるようにする
- 再実行時に過去の予想を追跡できるようにする

---

## 3. Prediction Data の位置づけ

Prediction Data は、以下の流れの中で Feature Data の後に生成される。

```text
Core Database
  ↓
Feature Data
  ↓
Prediction Agent
  ↓
Prediction Data
  ↓
Article Generation
  ↓
Validation
```

Prediction Data は、予想エージェントが Feature Data をもとに判断した結果である。

Prediction Data には、以下を保存する。

- Agent ごとのスコア
- Agent ごとの印
- Agent ごとの評価理由
- 注目馬・穴馬・消し馬フラグ
- 統括さんの最終印
- 統括さんの最終評価
- 買い目案
- 記事生成用コメント素材

---

## 4. 想定テーブル一覧

Prediction Database では、以下のテーブルを想定する。

| テーブル名 | 内容 |
| --- | --- |
| prediction_runs | 予想処理の実行単位 |
| prediction_agents | 予想エージェント定義 |
| agent_scores | Agentごとの出走馬スコア |
| agent_predictions | Agentごとの印・評価理由 |
| supervisor_predictions | 統括さんの最終予想 |
| bet_suggestions | 買い目案 |
| prediction_comments | 記事生成用コメント素材 |

初期実装では、`agent_scores` と `agent_predictions` を統合してもよい。

ただし、将来的な拡張性を考えると、スコアと文章・印を分離しておく方が扱いやすい。

---

## 5. 共通方針

### 5.1 prediction_version

Prediction Agent の評価ロジックは将来的に変更される可能性がある。

そのため、Prediction Data には `prediction_version` を持たせる。

例：

```text
prediction_v0.1.0
```

### 5.2 feature_version との紐づけ

Prediction Data は、どの Feature Version を利用して生成されたか追跡できるようにする。

これにより、レース後検証時に以下を確認できる。

- どの Feature を使って予想したか
- どのロジックで予想したか
- 再実行前後で何が変わったか

### 5.3 prediction_run_id

予想処理の実行単位を追跡するため、Prediction Data には `prediction_run_id` を持たせる。

これにより、以下を追跡する。

- いつ予想したか
- どのレースを対象にしたか
- どの Agent を実行したか
- どの Feature Run を使ったか
- 予想処理が成功したか失敗したか

---

## 6. テーブル定義

## 6.1 prediction_runs

予想処理の実行単位を管理する。

### 主な用途

- 予想処理の履歴管理
- 再実行管理
- Feature Run との紐づけ
- Article Generation / Validation との紐づけ
- エラー調査

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| prediction_run_id | TEXT | yes | 予想実行ID |
| race_id | TEXT | yes | 対象レースID |
| prediction_version | TEXT | yes | Prediction Version |
| feature_version | TEXT | no | 使用した Feature Version |
| feature_run_id | TEXT | no | 使用した Feature Run ID |
| run_mode | TEXT | no | manual / batch / scheduled |
| status | TEXT | yes | pending / running / succeeded / failed |
| started_at | DATETIME | no | 開始日時 |
| finished_at | DATETIME | no | 終了日時 |
| error_message | TEXT | no | エラー内容 |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (prediction_run_id)
```

### 外部キー

```text
race_id -> races.race_id
feature_run_id -> feature_runs.feature_run_id
```

### インデックス案

```text
INDEX (race_id)
INDEX (prediction_version)
INDEX (feature_version)
INDEX (status)
INDEX (started_at)
```

---

## 6.2 prediction_agents

予想エージェント定義を保持する。

Agent の名称、役割、表示順、利用可否などを管理する。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| agent_id | TEXT | yes | Agent ID |
| agent_name | TEXT | yes | 表示名 |
| agent_type | TEXT | yes | index / condition / pedigree / trend / pace / supervisor |
| description | TEXT | no | Agent 説明 |
| enabled | INTEGER | yes | 有効フラグ |
| display_order | INTEGER | no | 表示順 |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (agent_id)
```

### 初期データ案

| agent_id | agent_name | agent_type |
| --- | --- | --- |
| index_agent | 指数予想屋さん | index |
| condition_agent | 得意条件予想屋さん | condition |
| pedigree_agent | 血統ロマン派さん | pedigree |
| race_trend_agent | レース傾向予想屋さん | trend |
| pace_agent | 展開予想屋さん | pace |
| supervisor_agent | 統括さん | supervisor |

---

## 6.3 agent_scores

Agent ごとの出走馬スコアを保持する。

これは、各 Prediction Agent が出走馬を数値評価した結果である。

### 主な用途

- Agent 内順位付け
- 統括さんによる集約
- Validation
- Article Generation の根拠表示

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| prediction_run_id | TEXT | yes | 予想実行ID |
| race_id | TEXT | yes | レースID |
| horse_id | TEXT | yes | 馬ID |
| agent_id | TEXT | yes | Agent ID |
| raw_score | REAL | no | Agent内の生スコア |
| normalized_score | REAL | no | 正規化スコア |
| rank | INTEGER | no | Agent内順位 |
| confidence | REAL | no | 信頼度 |
| score_version | TEXT | no | スコア計算Version |
| feature_version | TEXT | no | 使用Feature Version |
| created_at | DATETIME | yes | 作成日時 |

### 主キー

```text
PRIMARY KEY (prediction_run_id, race_id, horse_id, agent_id)
```

### 外部キー

```text
prediction_run_id -> prediction_runs.prediction_run_id
race_id -> races.race_id
horse_id -> horses.horse_id
agent_id -> prediction_agents.agent_id
```

### インデックス案

```text
INDEX (race_id, agent_id)
INDEX (horse_id)
INDEX (agent_id, rank)
INDEX (normalized_score)
```

---

## 6.4 agent_predictions

Agent ごとの印・評価理由を保持する。

スコアに基づき、各 Agent がどの馬をどう評価したかを保存する。

### 主な用途

- Agent別予想記事
- 統括さんによる集約
- Validation
- 振り返り記事

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| prediction_run_id | TEXT | yes | 予想実行ID |
| race_id | TEXT | yes | レースID |
| horse_id | TEXT | yes | 馬ID |
| agent_id | TEXT | yes | Agent ID |
| mark | TEXT | no | ◎ / ○ / ▲ / △ / ☆ / 消 |
| predicted_rank | INTEGER | no | 予想順位 |
| evaluation_summary | TEXT | no | 評価要約 |
| positive_reasons | TEXT | no | 高評価理由 |
| negative_reasons | TEXT | no | 不安材料 |
| recommended_flag | INTEGER | no | 注目馬フラグ |
| hidden_pick_flag | INTEGER | no | 穴馬フラグ |
| eliminate_flag | INTEGER | no | 消し馬フラグ |
| confidence | REAL | no | 信頼度 |
| prediction_version | TEXT | yes | Prediction Version |
| feature_version | TEXT | no | 使用Feature Version |
| created_at | DATETIME | yes | 作成日時 |

### 主キー

```text
PRIMARY KEY (prediction_run_id, race_id, horse_id, agent_id)
```

### 外部キー

```text
prediction_run_id -> prediction_runs.prediction_run_id
race_id -> races.race_id
horse_id -> horses.horse_id
agent_id -> prediction_agents.agent_id
```

### インデックス案

```text
INDEX (race_id, agent_id)
INDEX (race_id, mark)
INDEX (horse_id)
INDEX (agent_id, mark)
INDEX (hidden_pick_flag)
INDEX (eliminate_flag)
```

---

## 6.5 supervisor_predictions

統括さんによる最終予想を保持する。

複数の Prediction Agent の結果を集約した、メディア上の最終予想として扱う。

### 主な用途

- 統括予想記事
- 買い目生成
- Validation
- メディア掲載

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| prediction_run_id | TEXT | yes | 予想実行ID |
| race_id | TEXT | yes | レースID |
| horse_id | TEXT | yes | 馬ID |
| final_score | REAL | no | 統括スコア |
| final_rank | INTEGER | no | 最終順位 |
| final_mark | TEXT | no | 最終印 |
| final_reason | TEXT | no | 最終評価理由 |
| agreement_level | REAL | no | Agent間評価一致度 |
| risk_comment | TEXT | no | 不安材料 |
| value_comment | TEXT | no | 妙味コメント |
| bet_candidate_flag | INTEGER | no | 買い目候補フラグ |
| confidence | REAL | no | 信頼度 |
| prediction_version | TEXT | yes | Prediction Version |
| feature_version | TEXT | no | 使用Feature Version |
| created_at | DATETIME | yes | 作成日時 |

### 主キー

```text
PRIMARY KEY (prediction_run_id, race_id, horse_id)
```

### 外部キー

```text
prediction_run_id -> prediction_runs.prediction_run_id
race_id -> races.race_id
horse_id -> horses.horse_id
```

### インデックス案

```text
INDEX (race_id, final_mark)
INDEX (race_id, final_rank)
INDEX (horse_id)
INDEX (bet_candidate_flag)
```

---

## 6.6 bet_suggestions

買い目案を保持する。

買い目案は Prediction Data の一部として扱うが、実馬券購入とは分離する。

### 主な用途

- 統括予想記事
- Validation の買い目検証
- 回収率計算

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| bet_suggestion_id | TEXT | yes | 買い目案ID |
| prediction_run_id | TEXT | yes | 予想実行ID |
| race_id | TEXT | yes | レースID |
| agent_id | TEXT | no | 提案元Agent ID |
| bet_type | TEXT | yes | 単勝 / 複勝 / 馬連 / ワイド / 三連複など |
| selection | TEXT | yes | 買い目 |
| stake | INTEGER | no | 仮想購入金額 |
| confidence | REAL | no | 信頼度 |
| reason | TEXT | no | 買い目理由 |
| prediction_version | TEXT | yes | Prediction Version |
| created_at | DATETIME | yes | 作成日時 |

### 主キー

```text
PRIMARY KEY (bet_suggestion_id)
```

### 外部キー

```text
prediction_run_id -> prediction_runs.prediction_run_id
race_id -> races.race_id
agent_id -> prediction_agents.agent_id
```

### インデックス案

```text
INDEX (prediction_run_id)
INDEX (race_id)
INDEX (bet_type)
INDEX (agent_id)
```

### selection の表現例

```text
単勝: "05"
複勝: "05"
馬連: "05-08"
ワイド: "05-08"
三連複: "05-08-12"
```

初期段階では文字列で保持し、必要に応じて将来的に bet_selection_items のような明細テーブルへ分離する。

---

## 6.7 prediction_comments

記事生成用のコメント素材を保持する。

Agent が生成したコメント、統括さんが生成した総括コメントなどを保存する。

### 主な用途

- Article Generation
- Agent別予想記事
- 統括予想記事
- 見解比較記事
- 振り返り記事

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| comment_id | TEXT | yes | コメントID |
| prediction_run_id | TEXT | yes | 予想実行ID |
| race_id | TEXT | yes | レースID |
| horse_id | TEXT | no | 馬ID |
| agent_id | TEXT | no | Agent ID |
| comment_type | TEXT | yes | overall / pick / risk / value / eliminate / summary |
| comment_text | TEXT | yes | コメント本文 |
| tone | TEXT | no | 通常 / キャラ口調 / 記事向け |
| source_type | TEXT | no | agent / supervisor / system |
| prediction_version | TEXT | yes | Prediction Version |
| created_at | DATETIME | yes | 作成日時 |

### 主キー

```text
PRIMARY KEY (comment_id)
```

### インデックス案

```text
INDEX (prediction_run_id)
INDEX (race_id)
INDEX (horse_id)
INDEX (agent_id)
INDEX (comment_type)
```

---

## 7. 印の定義

Prediction Data では、以下の印を扱う。

| 印 | 意味 |
| --- | --- |
| ◎ | 本命 |
| ○ | 対抗 |
| ▲ | 単穴 |
| △ | 連下 |
| ☆ | 穴馬 |
| 消 | 消し・低評価 |

印は Agent ごとに独立して付与される。

統括さんは、各 Agent の印・スコア・評価理由をもとに最終印を決定する。

---

## 8. スコア方針

Agent ごとの `raw_score` は、Agent 内部の評価値である。

Agent ごとに評価軸が異なるため、raw_score はエージェント間で単純比較しない。

統括さんで集約する場合は、`normalized_score` を利用する。

スコアには以下の考え方を持たせる。

| カラム | 意味 |
| --- | --- |
| raw_score | Agent 内部の生スコア |
| normalized_score | 統括用に正規化したスコア |
| rank | Agent 内の順位 |
| confidence | 評価の信頼度 |

---

## 9. 評価理由の保存方針

評価理由は、記事生成と検証の両方で利用する。

初期段階では、`positive_reasons` / `negative_reasons` は TEXT として保存する。

例：

```text
positive_reasons:
- 近走のタイム指数が安定して高い
- 今回の距離条件が合う
- 先行力があり展開利を受けやすい

negative_reasons:
- 休み明けで状態面に不安
- 馬場が悪化すると信頼度が下がる
```

将来的には JSON 形式や reason_items テーブルに分離してもよい。

---

## 10. Article Generation との関係

Article Generation は Prediction Data をもとに記事を生成する。

主に参照するテーブル：

- agent_predictions
- supervisor_predictions
- bet_suggestions
- prediction_comments

Article Generation は、Prediction Data の判断結果を勝手に変更しない。

記事表現の整形は Article Generation の責務だが、印・スコア・本命馬・買い目案は Prediction Data に基づく。

---

## 11. Validation との関係

Validation は Prediction Data と実際のレース結果を比較する。

主に参照するテーブル：

- agent_scores
- agent_predictions
- supervisor_predictions
- bet_suggestions

Validation では、以下を検証する。

- Agent ごとの的中率
- 統括予想の的中率
- 印別成績
- 買い目別回収率
- 穴馬・消し馬の妥当性
- 条件別の得意不得意

---

## 12. 再実行方針

Prediction Agent は、同じレースに対して再実行される可能性がある。

再実行時の方針は以下とする。

- 同じ prediction_run_id では上書きしない
- 再実行時は新しい prediction_run_id を発行する
- prediction_version が同じでも、実行日時が異なれば別Runとして扱う
- Article / Validation は参照する prediction_run_id を明示する
- 公開済み記事に使った prediction_run_id は保持する

これにより、予想の再現性を確保する。

---

## 13. 初期実装の優先度

初期実装では、すべてのテーブルを同時に実装しなくてよい。

### 13.1 優先度 高

まず実装する。

- prediction_runs
- prediction_agents
- agent_scores
- agent_predictions
- supervisor_predictions

### 13.2 優先度 中

次に実装する。

- bet_suggestions
- prediction_comments

### 13.3 優先度 低

将来的に検討する。

- reason_items
- bet_selection_items
- agent_agreement_details
- prediction_snapshots

---

## 14. Feature Data との依存関係

Prediction Data は、主に以下の Feature Data を参照して生成される。

| Agent | 主な参照Feature |
| --- | --- |
| 指数予想屋さん | runner_feature_time_index, runner_feature_core |
| 得意条件予想屋さん | runner_feature_condition, runner_feature_core |
| 血統ロマン派さん | runner_feature_pedigree, sire_condition_stats, damsire_condition_stats |
| レース傾向予想屋さん | runner_feature_race_trend, race_condition_stats, course_bias_stats |
| 展開予想屋さん | runner_feature_pace, runner_feature_core |
| 統括さん | agent_scores, agent_predictions, supervisor用集約ロジック |

Prediction Data には Feature の値を複製しすぎない。

必要な場合は、使用した feature_version / feature_run_id を保持し、Feature Data を参照できるようにする。

---

## 15. Core Database との依存関係

Prediction Data は、主に以下の Core Database テーブルと紐づく。

| Prediction Data | 主な参照元 |
| --- | --- |
| prediction_runs | races |
| agent_scores | races, horses |
| agent_predictions | races, horses |
| supervisor_predictions | races, horses |
| bet_suggestions | races |
| prediction_comments | races, horses |

Prediction Data は Raw Data を直接参照しない。

---

## 16. 未確定事項

本ドキュメントは v0.1 の想定設計であり、以下は今後確認・調整する。

- agent_scores と agent_predictions を分離するか統合するか
- positive_reasons / negative_reasons を TEXT で持つか JSON で持つか
- bet_suggestions の selection を文字列で持つか明細化するか
- normalized_score の正規化方法
- 統括さんの final_score 計算方法
- agreement_level の計算方法
- confidence の定義
- prediction_comments を別テーブルにする必要があるか
- 公開済み記事との参照関係
- SQLite 前提でよいか、将来的に PostgreSQL へ移行するか

---

## 17. 次に作成するドキュメント

本ドキュメントの次に、以下を作成する。

- article_schema.md
- validation_schema.md
- time_index_rules.md
- index_agent.md
- supervisor_agent.md
