# JV-Link Migration Notes

## 1. 目的

本ドキュメントは、過去プロジェクトで作成した JV-Link / JRA-VAN 取得基盤を、新しい競馬メディア基盤プロジェクトへ移植するための指示書である。

新プロジェクトでは、競馬予想ロジックや記事生成ロジックを新しく設計する一方で、JV-Link からデータを取得し、SQLite へ正規化保存する土台は過去プロジェクトの成果を再利用する。

このドキュメントでは、以下を定義する。

- 旧プロジェクトから再利用するもの
- 新プロジェクトでは再利用しないもの
- 新プロジェクトで新たに設計するもの
- 初期セットアップ手順
- 動作確認手順
- 注意点

---

## 2. 前提

JV-Link / JRA-VAN の取得処理には、以下の前提がある。

- Windows 環境で実行する
- JRA-VAN Data Lab. の契約が有効である
- JRA-VAN SDK がインストールされている
- Windows から JV-Link COM を利用できる
- データ取得は C# バッチが担当する
- Python 側は、保存済み SQLite データを読むだけにする
- JV-Link の cache path は固定する

本プロジェクトでは、以下の方針を採用する。

```text
JV-Link / JRA-VAN
  ↓
C# batch
  ↓
SQLite normalized tables
  ↓
Python feature / prediction / article layer
```

---

## 3. 参照元資料

本ドキュメントは、旧プロジェクトの以下資料を前提にする。

```text
docs/database-data-inventory.md
docs/derived-data-boundary.md
docs/jvlink-batch.md
docs/reusable-jravan-foundation.md
```

| 資料 | 役割 |
| --- | --- |
| database-data-inventory.md | 現行DBのテーブル、状態、取り込み元、主要カラムの棚卸し |
| derived-data-boundary.md | DBに常設保存する派生データとAgent側で都度計算するデータの境界 |
| jvlink-batch.md | JV-Link取得バッチの設計、dataspec、コマンド、運用メモ |
| reusable-jravan-foundation.md | 別プロジェクトへ再利用すべき取得基盤の整理 |

---

## 4. 移植方針

新プロジェクトでは、旧プロジェクトのすべてをコピーするのではなく、以下のように分離して移植する。

```text
再利用する:
- JV-Link 取得バッチ
- Raw / Core に近い生データ保存スキーマ
- 同期コマンド
- dataspec 知見
- 運用上の注意

再利用しない:
- 旧プロジェクト固有の予想Agent
- 旧プロジェクト固有の特徴量キャッシュ
- 旧プロジェクト固有のスコアリング結果
- 旧プロジェクト固有の記事生成ロジック
```

新プロジェクトでは、取得基盤は再利用し、Feature / Prediction / Article / Validation は新設計に合わせて作り直す。

---

## 5. 旧プロジェクトからコピーするもの

### 5.1 JV-Link 取得バッチ

以下を再利用候補とする。

```text
jvlink-batch/src/JvDataBatch/
```

主な内容：

```text
Program.cs
App/BatchRunner.cs
JvLink/Interop/RealJvLinkClient.cs
Normalize/JvRecordParser.cs
Storage/Sqlite/*
Storage/Parquet/*
```

再利用目的：

- JV-Link COM 呼び出し
- JVInit / JVOpen / JVGets / JVClose
- レコード種別判定
- SDK構造体へのパース
- SQLiteへの正規化保存
- 同期コマンドの再利用

### 5.2 SQLite 生データスキーマ

以下を再利用候補とする。

```text
jvlink-batch/src/JvDataBatch/schema.sql
```

再利用する主なテーブル：

```text
races
entries
results
horses
pedigree_ancestors
body_weights
workouts
race_laps
race_pace_metrics
payouts
checkpoints
```

これらは、JV-Link / JRA-VAN から取得したデータを正規化して保持する Layer 0 の土台として扱う。

### 5.3 運用コマンド

以下のコマンドは再利用候補とする。

```text
init-db
sync
sync-range
sync-entries
db-summary
vacuum-db
export-parquet
```

| コマンド | 用途 |
| --- | --- |
| init-db | SQLiteスキーマ作成 |
| sync --mode setup | 新しいcache pathの初回セットアップ |
| sync --mode incremental | 通常同期 |
| sync-range --from ... --to ... | 期間指定の履歴取り込み |
| sync-entries | 出馬表系の更新 |
| db-summary | テーブル行数確認 |
| vacuum-db | SQLiteファイルの再構築 |
| export-parquet | 分析用エクスポート。現状はCSV出力の場合あり |

### 5.4 dataspec 知見

新プロジェクトのMVPでは、以下を最小セットとする。

```text
RACE,DIFN,SLOP,WOOD
```

| dataspec | 主な用途 | 主なレコード | 保存先 |
| --- | --- | --- | --- |
| RACE | レース・出走・結果・払戻 | RA / SE / HR | races / entries / results / payouts |
| DIFN | 馬マスタ・血統 | UM | horses / pedigree_ancestors |
| SLOP | 坂路系調教 | HC | workouts |
| WOOD | ウッド系調教 | WC | workouts |

旧環境で確認済み：

```text
動作確認済み:
- DIFN
- SLOP
- WOOD
- BLDN
- TCVN
- RCVN

旧環境では reject:
- DIFF
- BLOD
- TCOV
- RCOV
```

ただし、dataspec の可否は環境差がありうるため、新環境でも probe-jvopen 等で確認する。

---

## 6. 旧プロジェクトからコピーしないもの

以下は新プロジェクトへそのまま持ち込まない。

```text
runner_feature_*
agent_scores
agent_predictions
prediction_results
旧プロジェクト固有の Agent 実装
旧プロジェクト固有の特徴量計算ロジック
旧プロジェクト固有の記事生成処理
```

理由：

- 新プロジェクトでは Feature / Prediction / Article / Validation を再設計している
- runner_feature_* は予想時点依存のキャッシュであり、主データとして常設保存する前提ではない
- Agent スコアや予想結果は旧プロジェクト固有の検証出力であり、新設計とは責務が異なる
- 条件実績集計は Agent 側または新Feature設計で再定義する

---

## 7. 新プロジェクトで新たに設計するもの

以下は、新プロジェクトの設計ドキュメントに従って新規に作る。

```text
docs/design/database/core_database_schema.md
docs/design/database/feature_schema.md
docs/design/database/prediction_schema.md
docs/design/database/article_schema.md
docs/design/database/validation_schema.md
docs/design/features/time_index_rules.md
```

特に、以下は旧プロジェクトのものをそのまま使わず、新設計に合わせる。

```text
Feature Data
Prediction Data
Article Data
Validation Data
```

---

## 8. 新プロジェクトで採用するデータレイヤ

新プロジェクトでは、以下のレイヤ分離を採用する。

```text
Layer 0: Raw / Core に近い生データ
  JV-Link / JRA-VAN 由来の正規化データ

Layer 1: Result Feature
  実走結果に対して一意に決まる派生データ

Layer 2: Runner / Aggregate Feature
  予想時点で生成する特徴量、または傾向辞書

Layer 3: Prediction Data
  Agent の判断結果

Layer 4: Article Data
  メディア掲載用記事

Layer 5: Validation Data
  レース後検証結果
```

旧プロジェクトの Layer 0 は基本的に再利用する。

旧プロジェクトの Layer 1 以降は、考え方を参考にしつつ、新プロジェクトの設計に合わせて再構築する。

---

## 9. 新プロジェクトでの推奨ディレクトリ配置

新プロジェクトでは、JV-Link取得基盤を以下のように配置する案とする。

```text
keiba-media-platform/
├─ jvlink-batch/
│  └─ src/JvDataBatch/
│
├─ db/
│  ├─ schema/
│  ├─ migrations/
│  └─ seeds/
│
├─ src/
│  ├─ acquisition/
│  ├─ raw/
│  ├─ core/
│  ├─ features/
│  ├─ agents/
│  ├─ articles/
│  ├─ validation/
│  └─ operation/
│
├─ docs/
│  ├─ requirements/
│  ├─ design/
│  └─ operations/
│
└─ config/
```

C# バッチは `jvlink-batch/` に分離し、Python 側の処理とは責務を分ける。

---

## 10. 推奨パス設定

旧プロジェクトの知見をもとに、以下のパスを推奨する。

```text
JV-Link cache:
E:\\jravan\\cache

SQLite DB:
E:\\jravan\\jravan.db

Export directory:
E:\\jravan\\parquet
```

注意：

- JV-Link の cache path は固定する
- cache path を変えると、JV-Link上は別の作業領域として扱われる
- 過去に別パスへダウンロード済みでも、新パスでは再初期化が必要になる場合がある
- C: と E: など複数ドライブにキャッシュ状態を分散させない

---

## 11. 初期セットアップ手順

### 11.1 前提確認

- Windows環境である
- JRA-VAN Data Lab. 契約が有効である
- JRA-VAN SDK がインストールされている
- JV-Link COM が利用可能である
- `E:\\jravan\\cache` が利用可能である
- `E:\\jravan\\jravan.db` を作成できる

### 11.2 スキーマ作成

```powershell
init-db
```

確認：

```powershell
db-summary
```

期待：

- SQLiteファイルが作成される
- Layer 0 の主要テーブルが作成される

### 11.3 新しいcache pathの初回セットアップ

新しい cache path を初めて使う場合のみ実行する。

```powershell
sync --mode setup
```

注意：

- 同じ cache path で何度も setup を乱用しない
- 通常運用では incremental を使う

### 11.4 通常同期

```powershell
sync --mode incremental
```

確認：

```powershell
db-summary
```

期待：

- races
- entries
- results
- horses
- payouts
- checkpoints

などにデータが入る。

### 11.5 履歴取り込み

長期間の backfill には `sync-range` を使う。

例：

```powershell
sync-range --from 2016-01-01 --to 2016-12-31
```

注意：

- 長期間を一気に取らない
- 年単位・月単位などに分割する
- JV-Link / 回線 / SQLite の負荷を見ながら進める

---

## 12. 動作確認チェックリスト

### 12.1 JV-Link接続

- JVInit が成功する
- JVOpen が成功する
- JVGets でレコードが返る
- JVClose が呼ばれる

### 12.2 dataspec確認

最低限、以下が動くことを確認する。

```text
RACE
DIFN
SLOP
WOOD
```

環境確認用に probe-jvopen 相当の確認を行う。

### 12.3 SQLite確認

以下のテーブルにデータが入ることを確認する。

```text
races
entries
results
horses
pedigree_ancestors
body_weights
workouts
payouts
checkpoints
```

### 12.4 データ内容確認

最低限、以下を確認する。

```text
races:
- race_id
- date
- course_name
- race_no
- distance
- surface
- track_condition

entries:
- race_id
- horse_id
- horse_no
- jockey_name
- trainer_name
- carried_weight

results:
- race_id
- horse_id
- finish_position
- finish_time
- last3f
- popularity
- win_odds

horses:
- horse_id
- horse_name
- sire_name
- dam_name
- damsire_name

payouts:
- race_id
- bet_type
- selection_key
- payout
```

---

## 13. 新設計との照合ポイント

### 13.1 races

旧テーブル：

```text
races.date
races.course_code
races.course_name
races.class_name
races.post_time
```

新設計：

```text
races.race_date
races.course_id
races.course_name
races.race_class
races.start_time
```

方針：

- 旧スキーマをすぐ壊さず、Python側でマッピングしてもよい
- 物理DBを変更する場合は migration で対応する
- まずは取得基盤の安定を優先する

### 13.2 entries / race_entries

旧テーブル名：

```text
entries
```

新設計では概念上：

```text
race_entries
```

方針：

- 物理テーブルは `entries` のままでもよい
- ドキュメント上は `race_entries` と呼ぶ場合、対応表を用意する
- Python側のRepositoryで吸収するのが安全

### 13.3 jockeys / trainers / courses

旧スキーマでは、騎手・調教師・競馬場は独立マスタ化されていない場合がある。

新設計では候補として以下を定義している。

```text
jockeys
trainers
courses
```

方針：

- 初期実装では必須にしない
- entries / races 内のコード・名前で扱う
- 必要になった段階でマスタ化する

### 13.4 odds_snapshots

旧プロジェクトでは、通常同期では `odds_snapshots` は使わない方針。

新プロジェクトでも初期MVPでは採用しない。

方針：

- 回収率検証は `payouts` を使う
- 直前オッズや人気変動分析は後続フェーズで扱う

---

## 14. 派生データ境界の採用方針

旧プロジェクトの派生データ境界は、新プロジェクトでも重要な参考にする。

### 14.1 DBに常設保存する

```text
生データ
結果固定の派生データ
再利用価値が高く定義が安定している基準値
```

例：

```text
races
entries
results
horses
body_weights
workouts
payouts
result_time_index_scores
time_index_baselines
```

### 14.2 DBに常設保存しない

```text
予想時点や解釈に依存する条件集計
Agentごとの見方で変わる適性評価
将来チューニングで定義が揺れやすい集計値
```

例：

```text
その馬のコース実績
距離帯実績
馬場適性実績
類似条件実績
condition_match_score
pace_match_score
pedigree_evidence_score
```

### 14.3 runner_feature_condition の扱い

`runner_feature_condition` は、旧プロジェクトでも常設主テーブルとしては採用しない方針だった。

新プロジェクトでも、以下のいずれかにする。

```text
- 一時キャッシュ用途に限定
- Agent側で都度計算
- 初期実装では未採用
```

---

## 15. 新プロジェクトでのMVPデータセット

新プロジェクトの初期MVPでは、以下を取得できればよい。

```text
RACE:
- races
- entries
- results
- payouts
- race_laps
- race_pace_metrics

DIFN:
- horses
- pedigree_ancestors

SLOP / WOOD:
- workouts

WH:
- body_weights
```

ただし、最初の動作確認では以下を優先する。

```text
RACE,DIFN
```

調教データはその後に追加する。

---

## 16. Codexへの実装指示メモ

Codexに移植作業を依頼する場合は、以下を伝える。

```text
このプロジェクトでは、JV-Link取得基盤のみ旧プロジェクトから再利用してください。

再利用対象:
- jvlink-batch/src/JvDataBatch/
- jvlink-batch/src/JvDataBatch/schema.sql
- init-db / sync / sync-range / sync-entries などの取得運用コマンド

再利用しない対象:
- runner_feature_*
- agent_scores
- agent_predictions
- prediction_results
- 旧Agentロジック
- 旧記事生成ロジック

新プロジェクトでは、Raw/Core相当の取得基盤を先に安定させてください。
Feature / Prediction / Article / Validation は docs/design 配下の新設計に従って実装してください。

まずは init-db、sync --mode incremental、db-summary が動くところまで確認してください。
```

---

## 17. 最初の実装ゴール

移植直後の最初のゴールは以下とする。

```text
1. C# JV-Link batch がビルドできる
2. init-db が成功する
3. sync --mode incremental が成功する
4. db-summary で行数が確認できる
5. races / entries / results / horses / payouts にデータが入る
6. Python から SQLite を読み出せる
```

ここまでできれば、次に以下へ進む。

```text
7. time_index_baselines を生成する
8. result_time_index_scores を生成する
9. runner_feature_time_index を生成する
10. Prediction Agent のMVPを作る
```

---

## 18. 注意点

### 18.1 cache path

JV-Link の cache path は非常に重要である。

```text
E:\\jravan\\cache
```

を固定して使う。

過去に別パスへデータを取得していても、新しいcache pathでは再初期化が必要になる場合がある。

### 18.2 setup と incremental

`sync --mode setup` は、新しいcache pathの初回だけ使う。

通常運用では以下を使う。

```text
sync --mode incremental
```

### 18.3 odds

初期MVPでは odds_snapshots は使わない。

理由：

- 通常同期では空に近い運用だった
- オッズ時系列は取得・保存・解釈が複雑
- 回収率検証は payouts で開始できる

### 18.4 調教

調教は `SLOP` / `WOOD` で取得できるが、環境や取得期間によってデータ量が変わる可能性がある。

最初は RACE / DIFN を安定させ、その後に調教を追加する。

### 18.5 深い血統マスタ

`BLDN` は旧環境で動作確認済みだが、深い血統マスタ `HN` / `SK` / `BT` はSQLiteへ未接続だった。

初期MVPでは、`UM` 由来の horses / pedigree_ancestors を優先する。

---

## 19. 今後作るとよい補助資料

このドキュメントの後に、必要に応じて以下を作成する。

```text
docs/operations/jvlink_setup_runbook.md
docs/design/database/jvlink_core_mapping.md
docs/operations/backfill_plan.md
docs/operations/scheduled_tasks.md
```

特に `jvlink_core_mapping.md` は、旧物理スキーマと新Core設計の差分を吸収するために有用である。

---

## 20. まとめ

新プロジェクトでは、旧プロジェクトの JV-Link 取得基盤を再利用する。

ただし、再利用するのは主に以下に限定する。

```text
- JV-Link取得処理
- 生データ正規化スキーマ
- 同期コマンド
- dataspec知見
- 運用上の注意
```

Feature / Prediction / Article / Validation は、新プロジェクトの要件定義と詳細設計に合わせて新たに実装する。

初期ゴールは、まず JV-Link から安定してデータを取得し、SQLite に保存し、Python から読める状態を作ることである。
