# Operation Requirements

## 1. 目的

本ドキュメントでは、本システムにおける Operation の要件を定義する。

Operation は、Data Acquisition、Raw Data、Core Database、Feature Data、Prediction Agent、Article Generation、Validation の各処理を、いつ・どの順番で・どのように実行するかを管理するための運用設計である。

本フェーズの目的は、競馬メディア基盤を継続的に稼働させるために必要な実行フロー、スケジュール、手動・自動運用、エラー対応、再実行方針を明確にすることである。

本ドキュメントでは、運用対象、実行タイミング、運用モード、ジョブ管理、失敗時対応、公開フロー、監視・ログの方針を定義する。

---

## 2. Operation の定義

Operation とは、本システム全体を安定して動かすための運用処理である。

本システムでは、以下の処理が継続的に実行される。

- データ取得
- Raw Data 更新
- Core Database 更新
- Feature Data 生成
- Prediction Agent 実行
- Article Generation 実行
- Validation 実行
- 必要に応じたCMS連携
- ログ記録
- エラー検知
- 再実行

Operation は、各処理そのものの詳細ロジックを定義するものではない。

Operation は、それらの処理をどの順序で実行し、どの状態をもって成功・失敗とみなすかを定義する。

---

## 3. Operation の基本思想

本システムでは、最終的に全件取得・全件予想・全件検証を自動化できる構成を目指す。

ただし、記事公開については、システム内部で生成された予想や記事の中から、メディアとして公開する対象を選択できる構成とする。

つまり、以下を基本方針とする。

- データ取得は可能な限り全件自動化する
- 予想生成は可能な限り全レース自動化する
- 記事生成は自動化してよい
- 記事公開は初期段階では手動確認を挟む
- レース結果検証は自動化する
- 失敗時に再実行できるようにする
- 各処理の実行履歴を追跡できるようにする

Operation は、手動運用から開始してもよいが、将来的な自動化を前提に設計する。

---

## 4. 運用対象

Operation では、以下の処理を運用対象とする。

### 4.1 Data Acquisition

外部データソースから競馬データを取得する。

対象：

- races
- entries
- results
- horses
- pedigree_ancestors
- body_weights
- workouts
- race_laps
- race_pace_metrics
- payouts
- odds_snapshots

### 4.2 Raw Data 更新

取得したデータを Raw Data 層へ反映する。

対象：

- Raw Data の UPSERT
- 取得日時の記録
- 同期進捗の記録
- エラー状態の記録

### 4.3 Core Database 更新

Raw Data をもとに Core Database を更新する。

対象：

- races
- race_entries
- results
- horses
- pedigrees
- body_weights
- workouts
- race_laps
- race_pace_metrics
- payouts
- odds_snapshots
- 必要に応じた jockeys / trainers / courses

### 4.4 Feature Data 生成

Core Database をもとに Feature Data を生成する。

対象：

- Result Feature
- Aggregate Feature
- Runner Feature

### 4.5 Prediction Agent 実行

Feature Data をもとに各 Prediction Agent を実行する。

対象：

- 指数予想屋さん
- 得意条件予想屋さん
- 血統ロマン派さん
- レース傾向予想屋さん
- 展開予想屋さん
- 統括さん

### 4.6 Article Generation 実行

Prediction Data をもとに記事を生成する。

対象：

- キャラクター別予想記事
- 統括予想記事
- 見解比較記事
- 注目馬・穴馬記事
- レース後振り返り記事

### 4.7 Validation 実行

レース結果確定後に予想結果を検証する。

対象：

- 的中率
- 回収率
- 印別成績
- Agent 別成績
- 条件別成績
- 振り返り用素材

---

## 5. 全体運用フロー

本システムの基本運用フローは以下とする。

```text
開催前データ取得
        ↓
Raw Data 更新
        ↓
Core Database 更新
        ↓
出走表取得
        ↓
予想対象レース確定
        ↓
Feature Data 生成
        ↓
Prediction Agent 実行
        ↓
統括エージェント実行
        ↓
Article Generation
        ↓
記事確認・公開
        ↓
レース結果取得
        ↓
Validation 実行
        ↓
振り返り記事生成
        ↓
次回改善
```

各処理は独立して再実行できることが望ましい。

---

## 6. 実行タイミング

競馬データは、開催前・開催当日・レース後で取得可能な情報が変化する。

そのため、処理ごとに実行タイミングを分ける。

### 6.1 開催前

開催前に実行する処理。

- 開催情報取得
- レース情報取得
- 馬情報更新
- 血統情報更新
- 調教情報取得
- Core Database 更新
- Aggregate Feature 更新

主な目的：

- 週末開催に必要な基本情報を揃える
- 予想前に参照する基礎データを整える

### 6.2 出馬表公開後

出馬表公開後に実行する処理。

- entries 取得
- body_weights 以外の出走情報更新
- 予想対象レース確定
- Runner Feature 生成
- Prediction Agent 実行
- Article Generation 実行

主な目的：

- 今回の出走馬に対する予想を生成する
- 記事下書きを作成する

### 6.3 馬体重発表後

馬体重発表後に実行する処理。

- body_weights 取得
- 必要に応じた Runner Feature 再生成
- 必要に応じた Prediction Agent 再実行
- 必要に応じた記事更新

主な目的：

- 馬体重増減を予想に反映する
- 直前情報を反映した記事に更新する

### 6.4 レース直前

レース直前に実行する可能性がある処理。

- odds_snapshots 取得
- 必要に応じたオッズ関連 Feature 生成
- 必要に応じた買い目案更新

主な目的：

- オッズや人気を加味した直前コンテンツを作成する

初期段階では、レース直前処理は必須としない。

### 6.5 レース終了後

レース終了後に実行する処理。

- results 取得
- race_laps 取得
- race_pace_metrics 取得
- payouts 取得
- Core Database 更新
- Result Feature 生成
- Validation 実行
- 振り返り記事生成

主な目的：

- 予想結果を検証する
- 次回予想に利用する過去走評価を蓄積する

---

## 7. 運用モード

本システムでは、以下の運用モードを想定する。

### 7.1 手動実行モード

開発初期や検証段階では、各処理を手動で実行できることを前提とする。

用途：

- データ取得の確認
- Feature 生成の確認
- Agent 出力の確認
- 記事生成の確認
- エラー原因調査
- 過去レースでの検証

### 7.2 半自動運用モード

主要な処理は自動実行し、記事公開や重要な判断のみ人間が確認する。

用途：

- 初期運用
- メディア公開前の確認
- 記事品質の確認
- 予想コメントの確認

### 7.3 全自動運用モード

データ取得から予想生成、記事生成、検証までを自動実行する。

ただし、記事公開については、運用方針に応じて手動確認を残してもよい。

用途：

- 運用安定後
- 全レース予想
- 大量記事生成
- 自動検証

---

## 8. ジョブ管理

各処理はジョブとして管理する。

ジョブには以下の情報を持たせることが望ましい。

- job_id
- job_type
- target_date
- target_race_id
- started_at
- finished_at
- status
- error_message
- retry_count
- related_version
- execution_log_path

主なジョブ種別：

- data_acquisition_job
- raw_update_job
- core_update_job
- feature_generation_job
- prediction_job
- article_generation_job
- validation_job
- cms_publish_job

ジョブは、成功・失敗・実行中・再実行待ちなどの状態を管理できることが望ましい。

---

## 9. ジョブステータス

ジョブは以下のステータスを持つ。

| ステータス | 意味 |
| --- | --- |
| pending | 実行待ち |
| running | 実行中 |
| succeeded | 成功 |
| failed | 失敗 |
| retrying | 再実行中 |
| skipped | スキップ |
| canceled | キャンセル |

失敗したジョブは、原因を記録し、再実行可能な状態にする。

---

## 10. 再実行方針

各処理は、可能な限り冪等に設計する。

同じ対象に対して再実行しても、データが重複したり、矛盾した状態にならないことを目指す。

### 10.1 再実行対象

以下は再実行可能であることが望ましい。

- データ取得
- Raw Data 更新
- Core Database 更新
- Feature Data 生成
- Prediction Agent 実行
- Article Generation
- Validation

### 10.2 再実行単位

再実行単位は以下を想定する。

- 日付単位
- 開催単位
- レース単位
- Agent 単位
- 記事単位
- Validation Run 単位

### 10.3 再実行時の注意

再実行時には、以下を考慮する。

- 既存データを上書きするか
- 新しい Version として保存するか
- 古い記事を更新するか
- 新しい記事として生成するか
- Prediction Version を更新するか
- Feature Version を更新するか

予想結果や記事は、再実行によって内容が変わる可能性があるため、Version 管理を行う。

---

## 11. Version 管理

Operation では、各処理の Version を追跡できることが望ましい。

主な Version：

- Feature Version
- Prediction Version
- Article Version
- Validation Version

Version 管理により、以下を追跡できるようにする。

- どの Feature を使って予想したか
- どの Prediction Agent ロジックで予想したか
- どの記事がどの予想をもとに生成されたか
- どの検証ルールで結果を評価したか
- 再実行によって何が変わったか

Version は、記事生成・検証・改善において重要な追跡情報となる。

---

## 12. エラー対応

Operation では、各処理の失敗を検知し、原因を追跡できるようにする。

### 12.1 エラー分類

主なエラー分類は以下とする。

- データ取得失敗
- 外部データソース接続失敗
- パース失敗
- Raw Data 更新失敗
- Core Database 更新失敗
- Feature 生成失敗
- Prediction Agent 実行失敗
- Article Generation 失敗
- Validation 失敗
- CMS 連携失敗

### 12.2 エラー時の基本方針

エラー発生時は、以下を記録する。

- 発生したジョブ
- 対象レース
- 対象日付
- エラー内容
- 発生時刻
- 再実行可否
- 影響範囲

エラーが発生した場合でも、可能な限り他のレースや他の処理は継続できる構成を目指す。

---

## 13. ログ・監視

Operation では、各処理の実行ログを記録する。

主なログ内容：

- 実行開始時刻
- 実行終了時刻
- 対象データ
- 対象レース
- 処理件数
- 成功件数
- 失敗件数
- エラー内容
- 生成された Version
- 生成されたファイルや記事ID

初期段階では、ファイルログやDBログでよい。

将来的には、ダッシュボードや通知機能を検討する。

---

## 14. 公開運用

記事公開は、初期段階では手動確認を挟むことを基本とする。

### 14.1 初期運用

初期運用では、Article Generation の結果を draft または review として保存する。

人間が確認したうえで、公開対象を選択する。

### 14.2 将来運用

運用が安定した場合、特定条件の記事について自動公開を検討する。

例：

- 重賞予想記事
- 統括予想記事
- レース後振り返り記事
- 全レース簡易予想記事

ただし、自動公開する場合でも、生成元 Prediction Version と Article Version を追跡できることが必要である。

---

## 15. 実行優先度

全レースを対象に処理する場合、実行優先度を管理できることが望ましい。

優先度の例：

1. 重賞レース
2. メインレース
3. 注目レース
4. その他の中央競馬レース
5. 検証用過去レース

システム内部では全件処理を目指すが、処理時間や公開運用の都合により、優先度を設けることができる。

---

## 16. データ保持方針

Operation に関わる実行履歴やログは、後から検証できるように保持する。

保持対象：

- job 実行履歴
- Feature Run 履歴
- Prediction Run 履歴
- Article Generation Run 履歴
- Validation Run 履歴
- エラーログ
- CMS 連携ログ

保持期間や削除方針は、運用状況に応じて別途定義する。

---

## 17. 非機能要件

Operation は以下を満たすことを目標とする。

- 各処理を独立して実行できる
- 各処理を再実行できる
- 日付単位・レース単位で実行できる
- 処理結果を追跡できる
- 失敗時に原因を確認できる
- 失敗した処理だけを再実行できる
- Version を追跡できる
- 記事公開前に人間が確認できる
- 将来的な全自動運用に対応できる
- 全件処理と公開対象選択を分離できる

---

## 18. 本フェーズで扱わない内容

本ドキュメントでは以下は対象外とする。

- Raw Data の物理設計
- Core Database の物理設計
- Feature の具体的な計算式
- Prediction Agent の具体的なスコアリング
- 記事本文の詳細テンプレート
- WordPress API の詳細実装
- UI設計
- インフラ構成
- サーバー選定
- 本番監視基盤の詳細
- 実馬券購入

これらは後続フェーズ、または別途詳細設計で定義する。

---

## Appendix

関連する要件定義ドキュメントは以下とする。

- 00_project_overview.md
- 01_data_acquisition_requirements.md
- 02_raw_data_requirements.md
- 03_core_database_requirements.md
- 04_feature_requirements.md
- 05_prediction_agent_requirements.md
- 06_article_generation_requirements.md
- 07_validation_requirements.md
