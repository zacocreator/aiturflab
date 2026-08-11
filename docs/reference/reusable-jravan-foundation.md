# JRAVAN 再利用土台メモ

この文書は、別プロジェクトへ切り出しても再利用しやすいものをまとめたメモです。  
対象は主に次の2つです。

1. JRAVAN / JV-Link からデータを取得する方法
2. 取得データを正規化して保存するデータベース構成

予想ロジックや Agent 設計は含めません。

## 再利用価値が高いもの

### 1. JV-Link 取得バッチ

再利用対象:

- `jvlink-batch/src/JvDataBatch`
- JV-Link COM 呼び出し
- レコード判別とパース
- SQLite への正規化保存

これは別プロジェクトでもそのまま土台にしやすいです。

### 2. 生データ SQLite スキーマ

再利用対象:

- `jvlink-batch/src/JvDataBatch/schema.sql`
- `races`
- `entries`
- `results`
- `horses`
- `pedigree_ancestors`
- `workouts`
- `body_weights`
- `payouts`
- `race_pace_metrics`
- `checkpoints`

これは予想用途が変わっても使いやすいです。

### 3. 運用コマンド

再利用対象:

- `init-db`
- `sync`
- `sync-range`
- `sync-entries`
- `db-summary`
- `prune-db`
- `vacuum-db`

別プロジェクトでも、取得運用の基本形として流用できます。

## JRAVAN からデータ取得する方法

### 前提

- `JRA-VAN Data Lab.` 契約が有効
- Windows 環境
- JV-Link SDK / COM が利用可能
- C# から COM を呼び出せる

このリポジトリでは、取得は C# バッチが担当し、Python 側は保存済みデータを読むだけです。

### 基本フロー

1. `JVInit`
2. `JVOpen`
3. `JVGets` でレコードを順次取得
4. 先頭2文字でレコード種別を判別
5. SDK 構造体へパース
6. 分析用テーブルへ正規化
7. SQLite に `UPSERT`
8. `JVClose`

### 実装上の主な場所

- `jvlink-batch/src/JvDataBatch/Program.cs`
- `jvlink-batch/src/JvDataBatch/App/BatchRunner.cs`
- `jvlink-batch/src/JvDataBatch/JvLink/Interop/*`
- `jvlink-batch/src/JvDataBatch/Normalize/JvRecordParser.cs`
- `jvlink-batch/src/JvDataBatch/Storage/Sqlite/*`

## 現在扱っている主なレコード

| record | 用途 | 保存先 |
|---|---|---|
| `RA` | レース基本情報 | `races` |
| `SE` | 出走馬ごとの情報、結果 | `entries`, `results` |
| `UM` | 馬マスタ、血統 | `horses`, `pedigree_ancestors` |
| `WH` | 馬体重発表 | `body_weights` |
| `HC` | ハロン系調教 | `workouts` |
| `WC` | ウッド調教 | `workouts` |
| `HR` | 払戻 | `payouts` |

## dataspec の考え方

### まず最小で使うもの

- `RACE`
- `DIFN`
- `SLOP`
- `WOOD`

実務上の最小セット:

```text
RACE,DIFN,SLOP,WOOD
```

### 意味

- `RACE`
  - `RA`, `SE`, `HR` 系
- `DIFN`
  - 馬マスタ系
- `SLOP`
  - 調教 `HC`
- `WOOD`
  - 調教 `WC`

### この環境で確認できていること

- 動作確認済み:
  - `DIFN`, `SLOP`, `WOOD`, `BLDN`, `TCVN`, `RCVN`
- この環境では不採用 / reject:
  - `DIFF`, `BLOD`, `TCOV`, `RCOV`

別環境では差が出る可能性があるため、移植先でも `probe-jvopen` で確認したほうがよいです。

## 運用コマンド

### 初期化

- `init-db`
  - SQLite スキーマ作成

### 通常同期

- `sync --mode incremental`
  - 日常運用の基本

### 初回セットアップ

- `sync --mode setup`
  - 新しい JV-Link キャッシュパスを初めて使うときだけ

### 履歴取り込み

- `sync-range --from ... --to ...`
  - 長期間の backfill 用

### 予想当日向け更新

- `sync-entries`
  - 出馬表系の更新

## 推奨ディレクトリ構成

- JV-Link cache: `E:\jravan\cache`
- SQLite DB: `E:\jravan\jravan.db`
- export: `E:\jravan\parquet`

ポイント:

- キャッシュと DB を同じドライブに置く
- キャッシュパスは固定する
- パスを変えると JV-Link 上は別作業領域扱いになる

## SQLite で再利用しやすい基本テーブル

### `races`

1レース1行の基本表です。  
主な列:

- `race_id`
- `date`
- `course_code`
- `course_name`
- `race_no`
- `race_name`
- `distance`
- `surface`
- `turn`
- `weather`
- `track_condition`
- `class_name`
- `post_time`
- `field_size`

### `entries`

出走前情報です。  
主な列:

- `race_id`
- `horse_id`
- `frame_no`
- `horse_no`
- `jockey_name`
- `jockey_code`
- `trainer_name`
- `trainer_code`
- `age`
- `sex_code`
- `carried_weight`
- `body_weight`
- `body_weight_diff`
- `running_style_code`

### `results`

確定結果です。  
主な列:

- `race_id`
- `horse_id`
- `finish_position`
- `finish_time`
- `margin`
- `corner_order`
- `last3f`
- `popularity`
- `win_odds`

### `horses`

馬マスタです。  
主な列:

- `horse_id`
- `horse_name`
- `sex`
- `birth_year`
- `sire_name`
- `dam_name`
- `damsire_name`

### `pedigree_ancestors`

祖先展開用テーブルです。

### `workouts`

調教ラップの正規化テーブルです。

### `body_weights`

馬体重発表のテーブルです。

### `payouts`

払戻テーブルです。  
回収率系の検証で再利用しやすいです。

## 他プロジェクトへ持ち出すときの推奨分割

### A. そのまま持ち出す

- JV-Link 取得バッチ
- SQLite 生データスキーマ
- 同期運用コマンド

### B. 必要なら持ち出す

- `race_pace_metrics`
- `pedigree_ancestors`
- `workouts`
- `body_weights`

### C. 持ち出さなくてよい

- `runner_feature_*`
- `agent_scores`
- `agent_predictions`
- `prediction_results`

これらはこのプロジェクトの検証用キャッシュに近く、別案件の初期土台には不要です。

## 新プロジェクト開始時の推奨手順

1. `jvlink-batch` を取得基盤として切り出す
2. `schema.sql` の Layer 0 テーブルをそのまま使う
3. `init-db` と `sync --mode incremental` が動くことを確認する
4. 必要な dataspec だけ追加する
5. その後に新プロジェクト側の要件に合わせて派生テーブルを設計する

## この文書と一緒に見るとよいもの

- [jvlink-batch.md](C:\Users\mizum\Documents\Codex\2026-06-18\ai-mvp-jra-python-pandas-scikit\docs\jvlink-batch.md)
- [database-data-inventory.md](C:\Users\mizum\Documents\Codex\2026-06-18\ai-mvp-jra-python-pandas-scikit\docs\database-data-inventory.md)
- [derived-data-boundary.md](C:\Users\mizum\Documents\Codex\2026-06-18\ai-mvp-jra-python-pandas-scikit\docs\derived-data-boundary.md)
