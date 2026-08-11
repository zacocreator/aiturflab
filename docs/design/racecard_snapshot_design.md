# Racecard Snapshot Design

## 1. Purpose

出馬表を、予想時点で利用可能だった入力データとして保存する。

既存の `races / entries / results` は Core DB の最終ビューとして維持する。一方、予想運用では「その時点で見えていた出馬表」を固定する必要があるため、出馬表は `racecard_*` として別管理する。

これにより以下を防ぐ。

- レース後の人気、オッズ、着順、走破時計が予想入力へ混ざること
- 出馬表取得タイミングごとの出走取消、騎手変更、枠順変更の履歴が失われること
- Prediction / Article / Validation の再現性が崩れること

## 2. Source Dataspec

MVPでは `RACE` を最新出馬表の取得元にする。

SDK仕様書では `RACE` に以下が含まれる。

- `RA`: レース詳細
- `SE`: 馬毎レース情報
- `JG`: 競走馬除外情報

`TCVN / RCVN` は補てん情報であり、出馬表本体ではなく関連マスタや過去走の補完用途と見る。

## 3. Data Ownership

### Core Tables

- `races`
- `entries`
- `results`
- `horses`

役割:

- レース、出走馬、結果を統合的に参照する
- Feature生成、Validation、過去分析に使う
- レース後に更新されてもよい

### Racecard Snapshot Tables

- `racecard_snapshots`
- `racecard_entries`

役割:

- 予想時点で取得した出馬表を保存する
- 同じ `race_id` でも取得時刻ごとの履歴を持つ
- Prediction Agent の本番入力候補にする
- レース後に `results` と突き合わせて検証する

## 4. DDL

### 4.1 racecard_snapshots

```sql
CREATE TABLE IF NOT EXISTS racecard_snapshots (
  snapshot_id TEXT PRIMARY KEY,
  race_id TEXT NOT NULL,
  source_dataspec TEXT NOT NULL,
  source_record_types TEXT NULL,
  captured_at TEXT NOT NULL,
  jv_from_time TEXT NULL,
  jv_option INTEGER NULL,
  status TEXT NOT NULL,
  entry_count INTEGER NOT NULL DEFAULT 0,
  note TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
```

Status examples:

- `active`: 現在採用するsnapshot
- `captured`: 取得済みだが採用未確定
- `archived`: 古いsnapshot
- `failed`: 取得失敗

MVPでは `active` を最新snapshotとして読む。

### 4.2 racecard_entries

```sql
CREATE TABLE IF NOT EXISTS racecard_entries (
  snapshot_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  horse_id TEXT NOT NULL,
  frame_no INTEGER NULL,
  horse_no INTEGER NOT NULL,
  horse_name TEXT NULL,
  jockey_name TEXT NULL,
  jockey_code TEXT NULL,
  trainer_name TEXT NULL,
  trainer_code TEXT NULL,
  age INTEGER NULL,
  sex_code TEXT NULL,
  carried_weight REAL NULL,
  apprentice_code TEXT NULL,
  blinkers TEXT NULL,
  running_style_code TEXT NULL,
  entry_status TEXT NOT NULL DEFAULT 'entered',
  raw_status TEXT NULL,
  mining_prediction_time TEXT NULL,
  mining_prediction_rank INTEGER NULL,
  mining_prediction_confidence_plus REAL NULL,
  mining_prediction_confidence_minus REAL NULL,
  source_fetched_at TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (snapshot_id, horse_id)
);
```

MVPでは馬体重、直前オッズ、発走直前変更は含めない。これらは将来 `body_weight_snapshots` や `odds_snapshots` として別管理する。

## 5. Snapshot ID

形式:

```text
racecard_{race_id}_{source_dataspec}_{yyyyMMddHHmmss}
```

例:

```text
racecard_2026071202011001_RACE_20260712075218
```

## 6. C# Batch Behavior

`sync-entries` が出馬表snapshot保存を担当する。

処理:

- `RACE option=2` を使う
- JVOpenに渡す `fromTime` は開始時刻1点にする
- `to` は読み込み後のrace_id日付フィルタとして使う
- `RA` は `races` に保存する
- `SE` は `racecard_entries` に保存する
- `results` には保存しない
- Core `entries` には保存しない
- `horses` にはSE由来の馬名など最小情報を保存する

この分離により、予想時点の入力とレース後の結果を混ぜない。

## 7. Python Reader Policy

Prediction / preview 側では以下の優先順にする。

1. `racecard_entries` の最新 `active` snapshot
2. なければ既存 `entries`

fallbackは移行期用であり、本番予想では `racecard_entries` を前提にする。

## 8. Validation Boundary

Validationでは、予想時点snapshotとレース後結果を突き合わせる。

見る項目:

- racecardに存在した馬が実際に出走したか
- 出走取消、除外、騎手変更があったか
- `racecard_entries.entry_count` と実際の出走数の差
- prediction_run が参照した snapshot_id

## 9. Current Implementation Status

Implemented:

- `racecard_snapshots` / `racecard_entries` DDL
- `db-summary` で `racecard_*` 行数表示
- `RacecardRepository`
- `preview_racecards.py` の `racecard_entries` 優先読み
- `scan-jvread-types` によるRA/SE/JG確認
- `sync-entries` による `racecard_*` 保存
- 検証DBで `races=36 / racecard_snapshots=36 / racecard_entries=470` を確認

Not implemented yet:

- `JG` の出走取消・除外を `racecard_entries.entry_status` に反映
- `race_name / field_size` のRA parser改善
- 本体DBへの投入
- Prediction Agent の入力を完全に `racecard_entries` へ切り替え

## 10. Out Of Scope For MVP

- odds snapshot
- body weight snapshot
- 発走直前変更の高度な履歴管理
- supervisor predictionとの統合
- 自動更新
- Article本文への出馬表変更履歴の反映
