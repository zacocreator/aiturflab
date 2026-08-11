# Phase 2 Workout Design

## 1. Goal

Phase 2 の目的は、JV-Link の調教系データを安定取得し、`workouts` に蓄積し、対象レースの出走馬ごとに `runner_feature_workout` を生成できる状態を作ること。

この段階では、調教を Prediction の主スコアに強く入れない。

優先順位は以下。

1. `WH / SLOP / WOOD` の取得運用を整理する
2. `workouts` への取り込みを安定させる
3. `runner_feature_workout` を生成する
4. Prediction / Article で補助材料として参照できるようにする

Phase 2 の初期位置づけは以下。

- 調教は主スコアではなく補助特徴量
- 記事コメント材料としても使う
- `workout_agent_v0` の本格導入は後続でよい

---

## 2. Scope

Phase 2 で扱う対象は以下。

- JV-Link `WH`
- JV-Link `SLOP`
- JV-Link `WOOD`
- Core の `workouts`
- Core の `body_weights`
- Feature の `runner_feature_workout`

Phase 2 の中核は `SLOP / WOOD -> workouts -> runner_feature_workout` である。

`WH` は厳密には `body_weights` 側のデータだが、レース前の馬体変化とあわせて調教解釈に近い補助材料になるため、Phase 2 設計では並行対象として扱う。

---

## 3. Role Of WH / SLOP / WOOD

## 3.1 WH

役割:

- 馬体重発表の取得
- レース直前の状態補助情報
- 記事コメントや補助判定の材料

保存先:

- `body_weights`

Phase 2 での位置づけ:

- `runner_feature_workout` の主ソースではない
- ただし将来的に `workout_comment` や Article の注意コメントで併用しやすい
- まずは取得・更新手順だけ整理し、Feature 本体には直接混ぜすぎない

## 3.2 SLOP

役割:

- 坂路系調教データの取得
- JV-Link 上では `HC` レコードとして返る
- 調教本数、最終追い日、終い 1F、全体時計の主要ソース

保存先:

- `workouts`

Phase 2 での位置づけ:

- `runner_feature_workout` の主要ソース
- ウッドと並んで補助特徴量の中心

## 3.3 WOOD

役割:

- ウッド系調教データの取得
- JV-Link 上では `WC` レコードとして返る
- 調教コース種別、距離、ラップ系列の主要ソース

保存先:

- `workouts`

Phase 2 での位置づけ:

- `runner_feature_workout` の主要ソース
- SLOP と同等に扱うが、初期コメント生成ではコース種別の違いを残す

---

## 4. Current Implementation Status

## 4.1 C# batch 側

現状確認できていること:

- `WH` は `JvRecordParser` に実装済み
- `HC` は `ParseHanroWorkout()` で実装済み
- `WC` は `ParseWoodWorkout()` で実装済み
- `SqliteRepository.UpsertWorkoutAsync()` は実装済み
- `schema.sql` に `workouts` テーブルが存在する

つまり、C# 側は完全な新規実装ではなく、既存移植基盤の接続整理が中心になる。

## 4.2 Python 側

現状:

- `runner_feature_workout` は未実装
- workout repository は未実装
- Prediction / Article から workouts を読む経路は未実装

---

## 5. C# Batch Addition Policy

Phase 2 では、C# batch に対して大きな構造変更は避ける。

方針:

1. 既存の `WH / HC / WC` パース資産を再利用する
2. dataspec 指定で `SLOP / WOOD` を sync 対象に追加する
3. `WH` は `body_weights` への更新系として並行確認する
4. まずは `sync-range` または差分 sync で `SLOP / WOOD` の取得可否を確認する
5. `workouts` の UPSERT を安定させる

追加で必要になりうるもの:

- `SLOP / WOOD` を対象にした `probe-jvopen`
- dataspec 単位の sync 実行例
- `db-summary` における `workouts` 行数確認

避けること:

- Phase 2 時点で C# 側の workouts schema を大規模に入れ替えること
- `workouts` を新別名テーブルへ分割すること

---

## 6. Workouts Table: Current State And Gaps

## 6.1 現在の物理構造

`jvlink-batch/src/JvDataBatch/schema.sql` の現行 `workouts` は、以下のような raw寄り物理構造を持つ。

主要カラム:

- `training_type`
- `horse_id`
- `training_date`
- `training_time`
- `training_center`
- `course`
- `course_around`
- `total_10f ... total_2f`
- `lap_10f ... lap_1f`
- `fetched_at`

主キー:

- `(training_type, horse_id, training_date, training_time)`

この構造は、C# batch で `HC / WC` をそのまま安定保存するには適している。

## 6.2 docs 上の論理 schema との差

`docs/design/database/core_database_schema.md` の論理 `workouts` は、より正規化された以下の形を想定している。

- `workout_id`
- `workout_date`
- `location`
- `course_type`
- `distance`
- `time_total`
- `lap_1f ... lap_4f`
- `comment`

つまり、現状は以下の差がある。

- 物理テーブルは raw寄り
- 論理テーブルは読みやすい正規化寄り

## 6.3 Phase 2 の方針

Phase 2 では、`workouts` の物理テーブルを大きく作り替えない。

理由:

- 既存 C# batch の UPSERT がすでにある
- 物理スキーマ変更は Raw/Core の安定性を崩しやすい
- Python 側で吸収し、Feature 生成時に正規化解釈すれば十分

結論:

- 物理 `workouts` は現行維持
- Python repository / loader で論理解釈する
- 必要なら将来 Phase 3 以降で logical view 相当を追加する

## 6.4 不足カラム

Phase 2 MVP で、物理 `workouts` に必須の追加カラムは原則なしとする。

ただし、将来的に欲しくなる候補はある。

候補:

- `source_spec` または `record_type`
  - `SLOP/WOOD` と `HC/WC` の対応確認用
- `updated_at`
  - 取得後再更新を追いやすくする

ただし MVP では、まず既存の

- `training_type`
- `training_date`
- `training_time`
- `course`
- `course_around`
- `lap_1f`
- `total_*`

から十分に特徴量を作る。

---

## 7. Runner Feature Workout DDL Proposal

Phase 2 では `runner_feature_workout` を新規作成する。

初期 DDL 案:

```sql
CREATE TABLE IF NOT EXISTS runner_feature_workout (
  race_id TEXT NOT NULL,
  horse_id TEXT NOT NULL,
  latest_workout_date TEXT NULL,
  days_since_latest_workout INTEGER NULL,
  workout_count_7d INTEGER NOT NULL,
  workout_count_14d INTEGER NOT NULL,
  workout_count_30d INTEGER NOT NULL,
  latest_course_type TEXT NULL,
  latest_distance INTEGER NULL,
  latest_time REAL NULL,
  latest_last_3f REAL NULL,
  latest_last_1f REAL NULL,
  best_time_30d REAL NULL,
  avg_time_30d REAL NULL,
  workout_intensity_score REAL NULL,
  workout_freshness_score REAL NULL,
  workout_feature_confidence REAL NOT NULL,
  workout_comment TEXT NULL,
  feature_version TEXT NOT NULL,
  feature_run_id TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (race_id, horse_id, feature_version)
);
```

推奨 index:

```sql
CREATE INDEX IF NOT EXISTS idx_runner_feature_workout_horse
  ON runner_feature_workout (horse_id);

CREATE INDEX IF NOT EXISTS idx_runner_feature_workout_race
  ON runner_feature_workout (race_id);

CREATE INDEX IF NOT EXISTS idx_runner_feature_workout_version
  ON runner_feature_workout (feature_version);
```

備考:

- 既存 `feature_schema.md` の簡易案より少し広げる
- `latest_*` と `30d` 集計を両方持つ
- 初期から `workout_comment` を持たせ、Article で使いやすくする

---

## 8. Initial Feature Definitions

`runner_feature_workout` の初期特徴量定義は以下とする。

## 8.1 ID / Timestamp

- `race_id`
- `horse_id`
- `feature_version`
- `feature_run_id`
- `created_at`
- `updated_at`

## 8.2 Latest Workout Snapshot

- `latest_workout_date`
  - 対象レース日より前で最も新しい調教日
- `days_since_latest_workout`
  - `race_date - latest_workout_date`
- `latest_course_type`
  - 最新調教のコース種別
- `latest_distance`
  - 最新調教の距離
- `latest_time`
  - 最新調教の全体時計
- `latest_last_3f`
  - 最新調教の終い3F
- `latest_last_1f`
  - 最新調教の終い1F

## 8.3 Recent Counts

- `workout_count_7d`
- `workout_count_14d`
- `workout_count_30d`

定義:

- 対象レース日より前 7 / 14 / 30 日以内に存在する調教本数
- 同一 race の当日情報は使わない

## 8.4 Time Aggregates

- `best_time_30d`
  - 30日内の最速全体時計
- `avg_time_30d`
  - 30日内の全体時計平均

注記:

- `best_time_30d` は小さいほど速い
- Prediction へ直接入れる際は向きに注意する
- `latest_time / best_time_30d / avg_time_30d` は、`course_type` や `distance` が異なる調教をまたいで強い比較値として扱わない
- 例:
  - 坂路 4F とウッド 6F を同列の優劣指標にしない
  - Phase 2 では参考値・コメント材料として扱う
  - 本格比較は将来のコース別補正や正規化後に行う

## 8.5 Derived Scores

- `workout_intensity_score`
- `workout_freshness_score`

初期方針:

- `workout_intensity_score`
  - 本数と近さを合わせた簡易スコア
  - 例: 30日内本数、14日内本数、最新終い1F の有無で段階化
- `workout_freshness_score`
  - 最終追い切りの近さ
  - 例: 0-3日, 4-7日, 8-14日, 15日超で段階評価

初期は絶対評価ではなく、説明可能なルールベースを優先する。

## 8.6 Free Text

- `workout_comment`

用途:

- Article コメント材料
- Prediction 補助理由の断片

例:

- `直近7日で2本、終い1Fあり`
- `30日内調教なし`
- `WOOD中心で本数十分`
- `坂路1本のみで軽め`

---

## 9. Mapping Raw Workouts To Logical Fields

現行物理 `workouts` から、以下のように論理値を解釈する。

## 9.1 course_type

候補ソース:

- `training_type`
- `course`
- `course_around`

初期ルール:

- `training_type = WOOD` -> `WOOD`
- `training_type = SLOP` または `HC` 系 -> `SLOP`
- それ以外は `UNKNOWN`

実装上は、C# が入れる `training_type` を第一優先にする。

## 9.2 distance

候補ソース:

- `total_10f ... total_2f` のどこまで値が埋まっているか

初期ルール:

- `total_10f ... total_2f` のうち、最も長い F 側で非NULLのものを距離として使う
- つまり `10F -> 9F -> 8F -> ... -> 2F` の順で探索する
- 例:
  - `total_6f` があり `total_7f` 以上が NULL -> `6F`
  - `total_4f` があり `total_5f` 以上が NULL -> `4F`

必要に応じてメートル換算は後回しにしてよい。
MVP では `4F / 5F / 6F` のようなハロン単位でも運用可能。

## 9.3 latest_time

候補ソース:

- 推定距離に対応する `total_Xf`

## 9.4 latest_last_3f

候補ソース:

- `lap_3f`
- `lap_2f`
- `lap_1f`

確認事項:

- `lap_3f / lap_2f / lap_1f` が
  - 各区間 1F ラップなのか
  - 残り 3F / 2F / 1F の累積時計なのか
  を、JV-Link parser の命名と実データで確認する

Phase 2 方針:

- 実装前に `inspect_workouts.py` で実データを観察する
- parser とサンプル値の確認が終わるまでは、`latest_last_3f = lap_3f` と固定しない
- もし各1Fラップなら、終い3Fは `lap_3f + lap_2f + lap_1f` を使う
- もし累積値なら、`lap_3f` をそのまま使う

## 9.5 latest_last_1f

候補ソース:

- `lap_1f`

---

## 10. Workout Feature Confidence

`workout_feature_confidence` は、調教データの量と鮮度から決める。

初期方針:

- 直近30日データなし: `0.0`
- 30日内 1本のみ: `0.3`
- 30日内 2本以上: `0.5`
- 14日内 2本以上: `0.7`
- 7日内 1本以上かつ終い1Fあり: `0.8`
- 7日内 2本以上かつ終い1F / 全体時計ともに十分: `0.9`

補正:

- `latest_last_1f` が NULL の場合は上限 `0.8`
- `latest_time` も `latest_last_1f` も NULL の場合は上限 `0.5`
- `course_type = UNKNOWN` の場合は `-0.1`
- Phase 2 では最大値を `0.9` に抑える
- `1.0` は将来のコース別補正・データ品質確認・正規化ルール確立後に解禁する

目的:

- 調教特徴量を強く効かせすぎない
- 情報不足時は Article / Prediction で弱い補助材料に留める

---

## 11. Leakage Rule

`runner_feature_workout` でも future leakage は避ける。

ルール:

- `target race date` より前の `workouts.training_date` のみ使う
- 同日内の扱いは MVP では単純化し、`training_date < race_date`
- 将来必要なら `training_time` と `race start_time` を使った同日制御を検討する

---

## 12. Connection To Prediction

Phase 2 時点での Prediction 接続方針は以下。

## 12.1 直接の主スコア化はしない

`strength_score` の主軸は引き続き `runner_feature_time_index` とする。

調教は以下のような補助用途に限定する。

- 同程度の馬の並び替え補助
- 推奨理由の補足
- 低信頼時の caution 材料

## 12.2 初期に参照する可能性がある項目

- `workout_feature_confidence`
- `days_since_latest_workout`
- `workout_count_14d`
- `latest_last_1f`
- `workout_intensity_score`
- `workout_freshness_score`

## 12.3 使い方の初期案

- `feature_confidence` が同程度なら、`workout_intensity_score` が高い馬を加点候補にする
- `days_since_latest_workout` が大きすぎる馬は caution 候補にする
- `workout_feature_confidence < 0.4` の馬は、調教コメントを出しすぎない

---

## 13. Connection To Article

Phase 2 での Article 接続はむしろ優先度が高い。

用途:

- `◎` の補強コメント
- `▲ / ☆` の妙味補足
- 低信頼レースでの注意コメント

初期コメント例:

- `直近2週で本数を積めている`
- `最終追い切りが近く、状態面は維持`
- `調教本数が少なく、上積みは読みづらい`
- `WOOD中心で負荷はかかっている`

設計方針:

- `workout_comment` を `runner_feature_workout` に保存
- Article input builder で必要時に補足文として参照
- まずはテンプレート文へ 1-2 行差し込むだけでよい

---

## 14. Phase 2 Implementation Order

推奨順は以下。

1. `SLOP / WOOD` の probe と sync 条件確認
2. 検証用 DB / cache で `SLOP / WOOD` 単独取得
3. `scripts/inspect_workouts.py` を追加して raw workouts を観察
4. `workouts` 行数と主要カラム充足率の確認
5. Python 側に workout repository を追加
6. `runner_feature_workout` schema を追加
7. `runner_feature_workout` generator を追加
8. 小範囲で生成確認
9. Article への補助コメント接続
10. Prediction preview に補助項目を入れるか判断

`inspect_workouts.py` で最低限見たい項目:

- `workouts` row count
- `training_type` 別件数
- `training_date` の min / max
- `horse_id` 件数
- `total_10f ... total_2f` の充足率
- `lap_3f / lap_1f` の充足率
- `course / course_around` の代表値

初期の小範囲確認対象:

- 2024-01
- race_id 指定で数レース

---

## 15. Phase 2 Completion Criteria

Phase 2 完了条件は以下。

1. `SLOP / WOOD` の取得が成功する
2. `workouts` にデータが蓄積される
3. `workouts` の主要カラム充足率を確認できる
4. `runner_feature_workout` を対象 race / horse ごとに生成できる
5. `workout_feature_confidence` を出せる
6. `workout_comment` を出せる
7. 少なくとも Article または Prediction preview のどちらかで参照できる

---

## 16. Out Of Scope For Phase 2

Phase 2 では以下はやらない。

- 調教を主スコアへ強く組み込むこと
- `workout_agent_v0` の本格保存
- 調教だけで独立した予想ロジック最適化
- 調教のコース別・厩舎別の高度な補正
- ラップ形状の詳細クラスタリング
- `WH` を `runner_feature_workout` に直接混ぜること
- ROI 最適化
- 自動運用化

---

## 17. Key Design Decisions

Phase 2 の重要判断を明示しておく。

1. `workouts` の物理 schema は当面維持する
2. Python 側で論理解釈して `runner_feature_workout` を作る
3. 調教は補助特徴量として始める
4. `workout_feature_confidence` を強めに使い、情報不足時の過信を防ぐ
5. 最初の接続先は Prediction 主スコアよりも Article 補助コメントを優先する

---

## 18. Open Questions

実装前に確認が必要な論点は以下。

- 現在の JV-Link 環境で `SLOP / WOOD` がどの期間まで安定取得できるか
- `training_type` の実保存値が `SLOP / WOOD` か、別表現か
- `distance` をハロン単位のまま扱うか、メートル相当に正規化するか
- `WH` を Phase 2 のどこまで同時に進めるか
- 記事文にどの程度まで調教コメントを出すか

---

## 19. First Practical Target

Phase 2 の最初の実務ゴールは以下とする。

```text
1. SLOP / WOOD の probe-jvopen が通る
2. 検証用DBに workouts が入る
3. 2024-01 の runner_feature_workout が生成できる
4. race_id 指定で出走馬ごとの調教特徴量を表示できる
5. workout_comment を記事入力へ渡せる
```
## 14. Notes Added During Implementation

- `runner_feature_workout` is now readable from the Article input layer by `race_id + horse_id`.
- Phase 2 keeps workout data out of the main Prediction strength score.
- Workout-derived text should remain reusable support material, not article-only hardcoded prose.
- Article uses a separate `workout_supplement` builder for major marked horses.
- `workout_feature_confidence < 0.4` suppresses workout supplements.
- Cross-course or cross-distance workout times should not be used for strong ranking claims in Phase 2.
## 15. Implementation Update 2026-07-09

The following items are now implemented in code:

- `runner_feature_workout` schema
- workout repository
- workout feature generator
- Article input layer integration by `race_id + horse_id`
- reusable workout supplement builder for article-facing output

Current integration policy:

- `runner_feature_workout` is readable from the Article input builder
- workout-derived text is handled as reusable support material, not article-only fixed prose
- Prediction main strength scoring still does **not** directly use workout features
- workout supplements are shown only when `workout_feature_confidence >= 0.4`
- cross-course or cross-distance workout times are not used for strong ranking claims in Phase 2

Article-facing text responsibilities:

- `workout_comment`
  - internal support material stored on `runner_feature_workout`
  - may exist for any horse when workout data is available
  - should be treated as reusable material for future agent / script / media outputs
- `workout_supplement`
  - derived display text for article-facing output
  - intentionally suppressed when `workout_feature_confidence < 0.4`
  - should not be treated as a raw stored feature column
- `workout_feature_confidence`
  - indicates workout data completeness / usability, not overall race prediction confidence

## 16. Phase 2 Workout MVP Completion Note

As of 2026-07-09, Phase 2 Workout is considered MVP-complete for the current scope.

Completed in MVP:

- `SLOP / WOOD` ingestion path is available and recent workout rows are stored in `workouts`
- `runner_feature_workout` can be generated and saved by `race_id + horse_id`
- Article input can read workout features and attach reusable workout supplements
- saved article preview can confirm workout supplements in article-facing output
- Prediction main strength scoring remains unchanged

Current limitations kept intentionally:

- workout coverage is still limited to the recently ingested period
- broad historical `SLOP / WOOD` backfill is not complete
- workout values are still support material, not a primary ranking signal

## 17. Broad Backfill Handling

The broad `SLOP / WOOD` backfill is intentionally separated from the core Phase 2 MVP implementation.

Operational planning for that work is maintained in:

- `docs/operations/workout_backfill_plan.md`

Reason:

- broad backfill is mainly an acquisition and operation concern
- the current MVP feature / article integration is already complete enough to validate the data path
- coverage expansion should proceed without tightly coupling feature logic, article logic, and long-running JV-Link operations
