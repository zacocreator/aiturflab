# Workout Backfill Plan

## 1. Goal

このドキュメントは、`SLOP / WOOD` の広い backfill を現在の MVP 構成を壊さずに進めるための運用方針を整理する。

目的は以下の3点。

- `workouts` を直近レースだけでなく、比較や Validation に使える範囲まで広げる
- `runner_feature_workout` の coverage を段階的に上げる
- 本体スナップショット DB を直接壊さず、検証後に安全にマージする

現時点では、workout は Prediction 主スコアではなく補助特徴量と Article 素材として扱う。この前提は backfill 後も維持する。

---

## 2. Current State

2026-07-09 時点の状態:

- 本体 DB: `E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db`
- `workouts` には直近取得分のみ格納済み
- `runner_feature_workout` は一部レースのみ生成済み
- Article input / save / preview では workout supplement を確認済み
- `scripts/summarize_runner_feature_workout.py` により coverage を確認できる

重要な前提:

- workout coverage は全期間で高いわけではない
- coverage の低さを性能差と誤認しないため、先に backfill の進捗を見える化する

---

## 3. Separation Policy

広い backfill は以下の3層に分離して扱う。

1. 取得層
   `SLOP / WOOD` を C# batch で SQLite に格納する
2. 特徴量層
   `runner_feature_workout` を race / horse 単位で生成する
3. 本体反映層
   検証済み `workouts` と `runner_feature_workout` を本体 DB へマージする

この分離により、途中で取得が止まっても本体 DB の Prediction / Article / Validation 層を壊さずに進められる。

---

## 4. Recommended Environment

広い backfill は本体 DB 直書きではなく、専用 cache と専用 DB を使う。

推奨:

- backfill cache: `E:\jravan\cache_workout_backfill`
- backfill DB: `E:\jravan\jravan_workout_backfill.db`

本体反映先:

- main DB: `E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db`

理由:

- setup ダイアログや cache 初期化の影響を本体 cache と分離できる
- 中途半端な取得状態を本体 DB に混ぜずに済む
- 取得量や coverage を先に検証できる

---

## 5. Dataspec Policy

扱う dataspec は以下。

- `SLOP`
- `WOOD`

運用ルール:

- `SLOP` と `WOOD` は同時に回さず、必ず単独で backfill する
- JVOpen は `option=3` を基本とする
- `sync-range` を使い、年または月単位に刻んで取得する
- `chunkEnd` は JVOpen に渡さず、`sync-range` 側の範囲制御に使う

コマンド例:

```powershell
JvDataBatch.exe probe-jvopen --dataspec SLOP --option 3 --from-time 20250101000000
JvDataBatch.exe probe-jvopen --dataspec WOOD --option 3 --from-time 20250101000000
```

```powershell
JvDataBatch.exe sync-range --dataspec SLOP --option 3 --from 2025-01-01 --to 2025-12-31 --chunk-days 31
JvDataBatch.exe sync-range --dataspec WOOD --option 3 --from 2025-01-01 --to 2025-12-31 --chunk-days 31
```

---

## 6. Backfill Priority

広い backfill といっても、最初から 2016-2026 を一気に回すのは避ける。

優先順:

1. `2025-01-01` 以降
2. `2024-01-01` 〜 `2024-12-31`
3. `2021-01-01` 〜 `2023-12-31`
4. 必要なら `2016-01-01` 〜 `2020-12-31`

理由:

- 現在の Prediction / Validation の主対象は `2021-01-01` 以降
- Article 確認や今後の比較に効くのは recent 側
- 2016-2020 は coverage 拡張としては有益だが、比較優先度は相対的に低い

Phase 2 の実運用上は、まず `2021-2026` を broad backfill の実質ゴールとみなし、その後に必要なら `2016-2020` を追加する。

---

## 7. Execution Units

### 7.1 First Pass

まずは以下の単位で回す。

- dataspec 単位
- 年単位
- `chunk-days=31`

例:

1. `SLOP 2025`
2. `WOOD 2025`
3. `SLOP 2024`
4. `WOOD 2024`

### 7.2 When To Narrow

以下のどれかが起きた場合は月単位へ落とす。

- setup ダイアログや SDK 側の対話が頻発する
- 年単位で極端に時間がかかる
- 一部期間だけ失敗する
- cache の状態が不安定になる

月単位へ落とす例:

```powershell
JvDataBatch.exe sync-range --dataspec SLOP --option 3 --from 2024-01-01 --to 2024-01-31 --chunk-days 31
```

### 7.3 Do Not Mix Specs

`SLOP` と `WOOD` を同一 run で混在させない。失敗時の切り分けと coverage 集計を簡単にするため、必ず片方ずつ完了させる。

---

## 8. Per-Stage Checks

各 backfill 段階で最低限確認する。

### 8.1 Before Fetch

- SDK パスと `JVLINK_SDK_STRUCT_PATH` が通っている
- backfill 用 cache path を使っている
- backfill 用 DB を使っている
- `probe-jvopen --option 3` が通る

### 8.2 After Fetch

- `db-summary` で `workouts` 件数が増えている
- `scripts/inspect_workouts.py` で `training_date` の範囲が狙いどおり
- `training_type` が `HANRO / WOOD` として保存されている

### 8.3 After Feature Generation

- `scripts/generate_runner_feature_workout.py` で対象 race の feature が生成できる
- `scripts/summarize_runner_feature_workout.py` で coverage が上がる
- `workout_feature_confidence` の分布が極端に 0.0 偏重でない

### 8.4 Before Main Merge

- backfill DB で Article preview まで最低限確認できる
- merge 対象期間の `workouts` 件数と `runner_feature_workout` coverage を記録する
- 本体 DB のバックアップを作る

---

## 9. Suggested Work Sequence

### Stage A: Backfill DB Build

1. backfill 用 DB を初期化する
2. `SLOP` の recent 年度を取得する
3. `WOOD` の recent 年度を取得する
4. `inspect_workouts.py` で raw を確認する

### Stage B: Coverage Build

1. 対象期間の race に対して `runner_feature_workout` を生成する
2. `summarize_runner_feature_workout.py` で coverage を確認する
3. coverage の低い年があれば dataspec 別に原因を切り分ける

### Stage C: Main Merge

1. 本体 DB バックアップ作成
2. `workouts` を UPSERT / merge
3. 必要 race の `runner_feature_workout` を本体 DB でも再生成
4. Article preview で workout supplement を再確認

---

## 10. Merge Policy

merge は一括置換ではなく、以下の方針にする。

- `workouts` は主キー基準で UPSERT
- `runner_feature_workout` は `race_id + horse_id + feature_version` 単位で再生成または置換
- 既存 Prediction / Validation / Article run は消さない

注意:

- broad backfill 後も Prediction 主スコアは変えない
- workout により過去の記事本文を勝手に再生成しない
- 比較対象は新しい run を作って残す

---

## 11. Coverage Targets

広い backfill の完了判定は「全期間100%」ではなく、段階的に置く。

### Phase 2A Target

- `2025-01-01` 以降の `workouts` が概ね取得済み
- 対象 recent レースで `runner_feature_workout` が高 coverage
- Article supplement の recent レース確認が安定

### Phase 2B Target

- `2021-01-01` 〜 現在の主要レース帯で coverage を比較可能な水準まで引き上げる
- Validation 比較時に「workout がないから差が見えない」状態を減らす

### Optional Extension

- `2016-01-01` 〜 `2020-12-31` まで拡張

---

## 12. Logging

backfill 実行時は、少なくとも以下を記録する。

- dataspec
- target period
- cache path
- db path
- option
- chunk size
- 開始時刻 / 終了時刻
- `workouts` 増分件数
- `runner_feature_workout` coverage
- エラー chunk

推奨記録先:

- `docs/operations/backfill_log.md`

workout backfill 用に section を分けるか、必要なら別ファイルに切り出す。

---

## 13. What This Plan Does Not Do

この plan ではまだ以下は行わない。

- workout を Prediction 主スコアへ強く反映すること
- `workout_agent_v0` の本実装
- `WH` を `runner_feature_workout` に直接混ぜること
- 自動スケジューリング
- 全期間の一括自動比較

---

## 14. Immediate Next Actions

次に着手する順は以下が妥当。

1. backfill 用 cache / DB を用意する
2. `SLOP 2025` を単独 backfill する
3. `WOOD 2025` を単独 backfill する
4. `inspect_workouts.py` と `summarize_runner_feature_workout.py` で coverage を確認する
5. 問題なければ `2024`、次に `2021-2023` へ広げる

この順なら、recent から coverage を上げつつ、本体 DB を壊さずに broad backfill を段階的に進められる。
