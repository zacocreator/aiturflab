# Validation Database Schema Design

## 1. 目的

本ドキュメントでは、本システムにおける Validation Data の物理設計案を定義する。

Validation Data は、Prediction Data と実際のレース結果を比較し、的中率、回収率、印別成績、Agent別成績、条件別成績、振り返り用素材を保存するデータである。

本ドキュメントは、実装前の v0.1 設計案として作成する。

実際の買い目生成方針、検証指標、運用レポート方針に応じて、後続フェーズで調整する。

---

## 2. 設計方針

Validation Database では、以下を基本方針とする。

- Prediction Data と Validation Data を分離する
- Validation Data は、予想結果の検証結果として扱う
- レース単位、Agent単位、出走馬単位、買い目単位で検証できるようにする
- 的中率と回収率を保存できるようにする
- Agentごとの得意不得意を分析できるようにする
- Article Generation の振り返り記事に利用できる素材を保存する
- Validation Version を管理する
- 対象となる Prediction Version / Feature Version を追跡できるようにする
- 再検証時に過去の検証結果を追跡できるようにする

---

## 3. Validation Data の位置づけ

Validation Data は、以下の流れの中でレース結果確定後に生成される。

```text
Prediction Data
  ↓
Race Results
  ↓
Validation
  ↓
Validation Data
  ↓
Article Generation / Improvement
```

Validation Data は、予想ロジックそのものではない。

Validation Data は、予想結果を評価し、次回以降の改善や振り返り記事に利用するための分析結果である。

---

## 4. 想定テーブル一覧

Validation Database では、以下のテーブルを想定する。

| テーブル名 | 内容 |
| --- | --- |
| validation_runs | 検証処理の実行単位 |
| race_validation_results | レース単位の検証結果 |
| agent_validation_results | Agent単位の検証結果 |
| horse_validation_results | 出走馬単位の検証結果 |
| bet_validation_results | 買い目単位の検証結果 |
| validation_summary_stats | 集計済み検証指標 |
| validation_review_notes | 振り返り記事用素材 |

初期実装では、`validation_runs`、`race_validation_results`、`agent_validation_results`、`horse_validation_results` を優先する。

---

## 5. 共通方針

### 5.1 validation_version

Validation の判定ルールや回収率計算方法は将来的に変更される可能性がある。

そのため、Validation Data には `validation_version` を持たせる。

例：

```text
validation_v0.1.0
```

### 5.2 target_prediction_run_id

Validation は、どの予想実行結果を検証したかを必ず追跡する。

同じレースに対して複数回予想を生成する可能性があるため、race_id だけでなく `prediction_run_id` を参照する。

### 5.3 target_feature_version

予想に使用された Feature Version を保持する。

これにより、どの Feature で生成した予想がどのような成績だったかを検証できる。

---

## 6. テーブル定義

## 6.1 validation_runs

検証処理の実行単位を管理する。

### 主な用途

- 検証処理の履歴管理
- 再検証管理
- Prediction Run との紐づけ
- エラー調査

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| validation_run_id | TEXT | yes | 検証実行ID |
| race_id | TEXT | yes | 対象レースID |
| prediction_run_id | TEXT | yes | 対象Prediction Run ID |
| validation_version | TEXT | yes | Validation Version |
| target_prediction_version | TEXT | no | 対象Prediction Version |
| target_feature_version | TEXT | no | 対象Feature Version |
| run_mode | TEXT | no | manual / batch / scheduled |
| status | TEXT | yes | pending / running / succeeded / failed |
| started_at | DATETIME | no | 開始日時 |
| finished_at | DATETIME | no | 終了日時 |
| error_message | TEXT | no | エラー内容 |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (validation_run_id)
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
INDEX (validation_version)
INDEX (status)
INDEX (started_at)
```

---

## 6.2 race_validation_results

レース単位の検証結果を保持する。

### 主な用途

- レース全体の的中判定
- 統括予想の評価
- レース後振り返り
- 期間集計の元データ

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| validation_run_id | TEXT | yes | 検証実行ID |
| race_id | TEXT | yes | レースID |
| prediction_run_id | TEXT | yes | Prediction Run ID |
| winner_horse_id | TEXT | no | 1着馬ID |
| second_horse_id | TEXT | no | 2着馬ID |
| third_horse_id | TEXT | no | 3着馬ID |
| top_pick_horse_id | TEXT | no | 統括本命馬ID |
| top_pick_finish_position | INTEGER | no | 統括本命馬の着順 |
| top_pick_hit_win | INTEGER | no | 本命単勝的中フラグ |
| top_pick_hit_place | INTEGER | no | 本命複勝的中フラグ |
| marks_hit_summary | TEXT | no | 印的中概要 |
| bet_hit_flag | INTEGER | no | 買い目的中フラグ |
| total_stake | INTEGER | no | 仮想購入金額 |
| total_payout | INTEGER | no | 払戻金額 |
| return_rate | REAL | no | 回収率 |
| result_summary | TEXT | no | 結果概要 |
| validation_comment | TEXT | no | 検証コメント |
| validation_version | TEXT | yes | Validation Version |
| created_at | DATETIME | yes | 作成日時 |

### 主キー

```text
PRIMARY KEY (validation_run_id, race_id)
```

### 外部キー

```text
validation_run_id -> validation_runs.validation_run_id
race_id -> races.race_id
prediction_run_id -> prediction_runs.prediction_run_id
winner_horse_id -> horses.horse_id
top_pick_horse_id -> horses.horse_id
```

### インデックス案

```text
INDEX (race_id)
INDEX (prediction_run_id)
INDEX (top_pick_hit_win)
INDEX (top_pick_hit_place)
INDEX (return_rate)
```

---

## 6.3 agent_validation_results

Agent単位の検証結果を保持する。

### 主な用途

- Agent別成績
- Agentごとの得意不得意分析
- Agent改善
- Agent別振り返り記事

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| validation_run_id | TEXT | yes | 検証実行ID |
| race_id | TEXT | yes | レースID |
| prediction_run_id | TEXT | yes | Prediction Run ID |
| agent_id | TEXT | yes | Agent ID |
| top_pick_horse_id | TEXT | no | Agent本命馬ID |
| top_pick_finish_position | INTEGER | no | 本命馬の着順 |
| top_pick_popularity | INTEGER | no | 本命馬の人気 |
| top_pick_win_odds | REAL | no | 本命馬の単勝オッズ |
| hit_win | INTEGER | no | 本命単勝的中フラグ |
| hit_place | INTEGER | no | 本命複勝的中フラグ |
| marked_horses_in_top3 | INTEGER | no | 印をつけた馬の3着内頭数 |
| hidden_pick_hit | INTEGER | no | 穴馬的中フラグ |
| eliminate_success | INTEGER | no | 消し馬成功フラグ |
| total_stake | INTEGER | no | 仮想購入金額 |
| total_payout | INTEGER | no | 払戻金額 |
| return_rate | REAL | no | 回収率 |
| validation_comment | TEXT | no | 検証コメント |
| validation_version | TEXT | yes | Validation Version |
| created_at | DATETIME | yes | 作成日時 |

### 主キー

```text
PRIMARY KEY (validation_run_id, race_id, agent_id)
```

### 外部キー

```text
validation_run_id -> validation_runs.validation_run_id
race_id -> races.race_id
prediction_run_id -> prediction_runs.prediction_run_id
agent_id -> prediction_agents.agent_id
top_pick_horse_id -> horses.horse_id
```

### インデックス案

```text
INDEX (race_id, agent_id)
INDEX (agent_id)
INDEX (hit_win)
INDEX (hit_place)
INDEX (return_rate)
```

---

## 6.4 horse_validation_results

出走馬単位の検証結果を保持する。

Agentが各馬をどう評価し、その馬が実際にどう走ったかを保存する。

### 主な用途

- Agentごとの馬評価検証
- 高評価馬の凡走分析
- 低評価馬の好走分析
- 消し馬精度の検証
- 振り返り記事用素材

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| validation_run_id | TEXT | yes | 検証実行ID |
| race_id | TEXT | yes | レースID |
| prediction_run_id | TEXT | yes | Prediction Run ID |
| agent_id | TEXT | yes | Agent ID |
| horse_id | TEXT | yes | 馬ID |
| mark | TEXT | no | Agentの印 |
| predicted_rank | INTEGER | no | 予想順位 |
| actual_finish_position | INTEGER | no | 実着順 |
| actual_finish_position_raw | TEXT | no | 中止・取消等を含む表記 |
| popularity | INTEGER | no | 人気 |
| win_odds | REAL | no | 単勝オッズ |
| hit_win | INTEGER | no | 単勝的中フラグ |
| hit_place | INTEGER | no | 複勝的中フラグ |
| evaluation_result | TEXT | no | correct / missed / overvalued / undervalued など |
| validation_note | TEXT | no | 検証メモ |
| validation_version | TEXT | yes | Validation Version |
| created_at | DATETIME | yes | 作成日時 |

### 主キー

```text
PRIMARY KEY (validation_run_id, race_id, agent_id, horse_id)
```

### 外部キー

```text
validation_run_id -> validation_runs.validation_run_id
race_id -> races.race_id
prediction_run_id -> prediction_runs.prediction_run_id
agent_id -> prediction_agents.agent_id
horse_id -> horses.horse_id
```

### インデックス案

```text
INDEX (race_id, horse_id)
INDEX (agent_id)
INDEX (mark)
INDEX (actual_finish_position)
INDEX (evaluation_result)
```

---

## 6.5 bet_validation_results

買い目単位の検証結果を保持する。

bet_suggestions が存在する場合に、払戻情報と照合して保存する。

### 主な用途

- 買い目検証
- 回収率計算
- 券種別成績
- 統括予想の収益性検証

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| bet_validation_id | TEXT | yes | 買い目検証ID |
| validation_run_id | TEXT | yes | 検証実行ID |
| race_id | TEXT | yes | レースID |
| prediction_run_id | TEXT | yes | Prediction Run ID |
| bet_suggestion_id | TEXT | no | 買い目案ID |
| agent_id | TEXT | no | Agent ID |
| bet_type | TEXT | yes | 券種 |
| selection | TEXT | yes | 買い目 |
| stake | INTEGER | yes | 仮想購入金額 |
| payout | INTEGER | no | 払戻金額 |
| hit_flag | INTEGER | no | 的中フラグ |
| return_rate | REAL | no | 回収率 |
| validation_version | TEXT | yes | Validation Version |
| created_at | DATETIME | yes | 作成日時 |

### 主キー

```text
PRIMARY KEY (bet_validation_id)
```

### 外部キー

```text
validation_run_id -> validation_runs.validation_run_id
race_id -> races.race_id
prediction_run_id -> prediction_runs.prediction_run_id
bet_suggestion_id -> bet_suggestions.bet_suggestion_id
agent_id -> prediction_agents.agent_id
```

### インデックス案

```text
INDEX (validation_run_id)
INDEX (race_id)
INDEX (bet_type)
INDEX (hit_flag)
INDEX (return_rate)
```

---

## 6.6 validation_summary_stats

期間や条件ごとの集計済み検証指標を保持する。

初期実装では都度集計でもよいが、記事化やダッシュボード化を見据えて保存候補とする。

### 主な用途

- Agent別レポート
- 条件別得意不得意
- 期間別成績
- 回収率推移
- メディア掲載用ランキング

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| summary_stat_id | TEXT | yes | 集計ID |
| aggregation_type | TEXT | yes | agent / mark / condition / period / bet_type |
| agent_id | TEXT | no | Agent ID |
| mark | TEXT | no | 印 |
| condition_key | TEXT | no | 条件キー |
| bet_type | TEXT | no | 券種 |
| from_date | DATE | no | 集計開始日 |
| to_date | DATE | no | 集計終了日 |
| race_count | INTEGER | no | 対象レース数 |
| bet_count | INTEGER | no | 買い目数 |
| hit_count | INTEGER | no | 的中数 |
| win_rate | REAL | no | 勝率 |
| place_rate | REAL | no | 複勝率 |
| total_stake | INTEGER | no | 購入金額合計 |
| total_payout | INTEGER | no | 払戻金額合計 |
| return_rate | REAL | no | 回収率 |
| validation_version | TEXT | yes | Validation Version |
| computed_at | DATETIME | yes | 計算日時 |

### 主キー

```text
PRIMARY KEY (summary_stat_id)
```

### インデックス案

```text
INDEX (aggregation_type)
INDEX (agent_id)
INDEX (mark)
INDEX (condition_key)
INDEX (from_date, to_date)
INDEX (return_rate)
```

---

## 6.7 validation_review_notes

振り返り記事用の素材を保持する。

Validation の結果から、良かった点・悪かった点・次回改善点を抽出して保存する。

### 主な用途

- レース後振り返り記事
- Agent改善メモ
- Feature改善メモ
- 運用レビュー

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| review_note_id | TEXT | yes | 振り返りメモID |
| validation_run_id | TEXT | yes | 検証実行ID |
| race_id | TEXT | yes | レースID |
| agent_id | TEXT | no | Agent ID |
| horse_id | TEXT | no | 馬ID |
| note_type | TEXT | yes | good / bad / missed / improvement / article_material |
| note_text | TEXT | yes | メモ本文 |
| related_feature_group | TEXT | no | 関連Feature |
| priority | INTEGER | no | 優先度 |
| created_at | DATETIME | yes | 作成日時 |

### 主キー

```text
PRIMARY KEY (review_note_id)
```

### インデックス案

```text
INDEX (validation_run_id)
INDEX (race_id)
INDEX (agent_id)
INDEX (horse_id)
INDEX (note_type)
```

---

## 7. 的中判定ルール

### 7.1 単勝的中

対象馬が1着の場合、単勝的中とする。

```text
hit_win = 1
```

### 7.2 複勝的中

対象馬が馬券圏内に入った場合、複勝的中とする。

原則：

| 出走頭数 | 複勝対象 |
| --- | --- |
| 8頭以上 | 3着以内 |
| 5〜7頭 | 2着以内 |
| 4頭以下 | 複勝対象外 |

```text
hit_place = 1
```

### 7.3 消し馬成功

Agent が `消` を付けた馬が馬券圏外だった場合、消し成功とする。

ただし、消し馬の検証ルールは後続で調整する。

### 7.4 穴馬的中

Agent が `☆` または hidden_pick_flag を付けた馬が馬券圏内に入った場合、穴馬的中とする。

---

## 8. 回収率計算ルール

回収率は以下で計算する。

```text
return_rate = total_payout / total_stake
```

例：

```text
total_stake = 1000
total_payout = 2500
return_rate = 2.5
```

パーセント表示する場合は、表示側で `return_rate * 100` とする。

初期実装では、仮想購入金額を固定してよい。

例：

- 1点100円
- 統括予想のみ買い目検証
- Agentごとの買い目検証は後回し

---

## 9. evaluation_result 定義

horse_validation_results の `evaluation_result` では、予想評価と実結果の関係を表す。

| evaluation_result | 意味 |
| --- | --- |
| correct | 高評価して好走 |
| missed | 低評価だったが好走 |
| overvalued | 高評価したが凡走 |
| undervalued | 評価が低すぎた |
| neutral | 特筆なし |
| excluded_correct | 消し評価が成功 |
| excluded_missed | 消し評価が失敗 |

初期段階では、厳密な自動判定が難しい場合、NULL または簡易ルールでよい。

---

## 10. Prediction Data との依存関係

Validation Data は、主に以下の Prediction Data を参照する。

| Validation Data | 主な参照元 |
| --- | --- |
| validation_runs | prediction_runs |
| race_validation_results | supervisor_predictions |
| agent_validation_results | agent_predictions, agent_scores |
| horse_validation_results | agent_predictions, agent_scores |
| bet_validation_results | bet_suggestions |
| validation_review_notes | agent_predictions, supervisor_predictions |

Validation Data は Prediction Data を変更しない。

---

## 11. Core Database との依存関係

Validation Data は、主に以下の Core Database を参照する。

| Validation Data | 主な参照元 |
| --- | --- |
| race_validation_results | races, results, payouts |
| agent_validation_results | results |
| horse_validation_results | results |
| bet_validation_results | payouts |

Validation Data は Raw Data を直接参照しない。

---

## 12. Article Generation との関係

Article Generation は、レース後振り返り記事を生成する際に Validation Data を参照する。

主に参照するテーブル：

- race_validation_results
- agent_validation_results
- horse_validation_results
- bet_validation_results
- validation_review_notes

Article Generation は、Validation Data の検証結果を勝手に変更しない。

---

## 13. 再検証方針

同じ Prediction Run に対して、検証ルールを変更して再検証する可能性がある。

再検証時の方針は以下とする。

- 新しい validation_run_id を発行する
- validation_version を更新する
- 古い検証結果は削除せず保持する
- 記事生成時には参照する validation_run_id を明示する

これにより、検証の再現性を確保する。

---

## 14. 初期実装の優先度

### 14.1 優先度 高

まず実装する。

- validation_runs
- race_validation_results
- agent_validation_results
- horse_validation_results

### 14.2 優先度 中

次に実装する。

- bet_validation_results
- validation_review_notes

### 14.3 優先度 低

将来的に検討する。

- validation_summary_stats

---

## 15. 未確定事項

本ドキュメントは v0.1 の想定設計であり、以下は今後確認・調整する。

- 複勝的中ルールの細部
- 消し馬成功の判定基準
- 穴馬的中の判定基準
- Agentごとの買い目検証を行うか
- bet_suggestions がない場合の回収率検証方法
- evaluation_result の自動判定ルール
- summary_stats を保存するか都度集計するか
- Validation結果をFeature改善へどう反映するか
- SQLite 前提でよいか、将来的に PostgreSQL へ移行するか

---

## 16. 次に作成するドキュメント

本ドキュメントの次に、以下を作成する。

- time_index_rules.md
- condition_feature_rules.md
- pedigree_feature_rules.md
- article_templates.md
