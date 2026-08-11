# レース後更新・振り返りフロー設計

最終更新: 2026-07-13

## 1. 目的

このドキュメントは、予想公開後からレース後振り返りまでの流れを整理する。

レース後処理には、性質の違う2つのフローがある。

1. 速報配信ベースの即時判定
2. JRA-VAN正式更新ベースのDB更新・正式Validation

この2つを混ぜると、速報値がCore DBの正式結果に混入したり、Validationの正本が曖昧になる。  
そのため、速報は速報、正式結果は正式結果として分離する。

## 2. 全体像

予想前:

```text
出馬表snapshot
  -> odds snapshot
  -> racecard preview
  -> prediction_run
  -> article
```

レース直後:

```text
速報結果
  -> quick result snapshot
  -> quick validation
  -> 速報振り返り素材
  -> SNS / 簡易記事 / キャラクター発話
```

翌週以降:

```text
JRA-VAN正式更新
  -> Core DB更新
  -> official validation
  -> 正式振り返り素材
  -> Feature / Agent改善材料
```

## 3. 速報Validation

### 3.1 目的

速報Validationは、メディア運用のための即時判定である。

主な用途:

- レース直後に「当たり / 外れ」を素早く確認する
- 本命馬、印上位、穴馬の結果を確認する
- SNSや速報記事、キャラクター発話の素材を作る
- 読者向けに即時のリアクションを出す

速報Validationは、学習・正式検証の正本ではない。

### 3.2 入力

入力候補:

- 保存済み `prediction_run_id`
- `race_id`
- 速報着順
- 速報払戻
- 速報人気 / オッズ
- 取消 / 除外 / 発走後除外などの速報情報

速報データの取得元は、今後選定する。  
この設計では、取得元の実装はまだ固定しない。

### 3.3 保存方針

速報結果はCore DBの `results / payouts` へ直接保存しない。

理由:

- 速報値は後で訂正される可能性がある
- JRA-VAN正式更新と差分が出る可能性がある
- Core DBは正式データの正本にしたい

速報はsnapshotとして別保存する。

### 3.4 テーブル案

#### quick_result_snapshots

速報結果の取得単位を保存する。

```sql
CREATE TABLE IF NOT EXISTS quick_result_snapshots (
  quick_result_snapshot_id TEXT PRIMARY KEY,
  race_id TEXT NOT NULL,
  source_name TEXT NOT NULL,
  source_url TEXT NULL,
  captured_at TEXT NOT NULL,
  status TEXT NOT NULL,
  note TEXT NULL,
  raw_payload_json TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
```

主なstatus:

- `captured`
- `parsed`
- `failed`
- `superseded`

#### quick_result_runners

速報着順を馬単位で保存する。

```sql
CREATE TABLE IF NOT EXISTS quick_result_runners (
  quick_result_snapshot_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  horse_id TEXT NULL,
  horse_no INTEGER NULL,
  horse_name TEXT NULL,
  finish_position INTEGER NULL,
  finish_position_raw TEXT NULL,
  popularity INTEGER NULL,
  win_odds REAL NULL,
  status TEXT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (quick_result_snapshot_id, race_id, horse_no)
);
```

#### quick_result_payouts

速報払戻を保存する。

```sql
CREATE TABLE IF NOT EXISTS quick_result_payouts (
  quick_result_snapshot_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  bet_type TEXT NOT NULL,
  selection_key TEXT NOT NULL,
  payout INTEGER NULL,
  popularity INTEGER NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (quick_result_snapshot_id, race_id, bet_type, selection_key)
);
```

#### quick_validation_runs

速報Validationの実行単位を保存する。

```sql
CREATE TABLE IF NOT EXISTS quick_validation_runs (
  quick_validation_run_id TEXT PRIMARY KEY,
  prediction_run_id TEXT NOT NULL,
  quick_result_snapshot_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  validation_version TEXT NOT NULL,
  status TEXT NOT NULL,
  started_at TEXT NULL,
  finished_at TEXT NULL,
  error_message TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
```

#### quick_validation_results

速報Validationのrace単位結果を保存する。

```sql
CREATE TABLE IF NOT EXISTS quick_validation_results (
  quick_validation_run_id TEXT NOT NULL,
  race_id TEXT NOT NULL,
  prediction_run_id TEXT NOT NULL,
  quick_result_snapshot_id TEXT NOT NULL,
  top_pick_horse_id TEXT NULL,
  top_pick_finish_position INTEGER NULL,
  top_pick_win INTEGER NULL,
  top_pick_place INTEGER NULL,
  marked_horses_in_top3 INTEGER NULL,
  winner_mark TEXT NULL,
  marks_hit_summary_json TEXT NULL,
  quick_review_summary TEXT NULL,
  validation_version TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (quick_validation_run_id, race_id)
);
```

### 3.5 速報振り返り素材

速報段階では、以下を出せれば十分とする。

- 本命が勝ったか
- 本命が馬券内に来たか
- 印上位が馬券内に何頭入ったか
- 勝ち馬に印があったか
- 穴印が好走したか
- 大きく外した場合の簡易コメント

この段階で、深い原因分析やFeature改善までは行わない。

## 4. 正式DB更新・正式Validation

### 4.1 目的

正式Validationは、学習・改善・長期集計の正本である。

主な用途:

- JRA-VAN正式データでCore DBを更新する
- 保存済みPredictionを正式結果と照合する
- Agent別・印別・条件別成績を蓄積する
- Feature / Agent改善材料にする
- 正式な振り返り記事や週次レビューの素材にする

### 4.2 入力

入力:

- JRA-VAN `RACE` の正式更新
- `RA / SE / HR`
- 必要に応じて `WH`
- 保存済み `prediction_run_id`
- 予想時点の `racecard_snapshot_id`
- 予想時点の `odds_snapshots`

### 4.3 更新対象

正式更新で更新するCore DB:

- `races`
- `entries`
- `results`
- `payouts`
- `race_laps`
- `race_pace_metrics`
- `body_weights`

既存の `racecard_entries` は、予想時点snapshotなので上書きしない。

### 4.4 Validation保存先

正式Validationは既存の以下を使う。

- `validation_runs`
- `validation_race_results`
- `validation_horse_results`

現時点では、速報用とは分ける。  
速報Validationを正式Validationテーブルへ混ぜない。

## 5. prediction_run_id との紐づけ

レース後Validationでは、必ず `prediction_run_id` を基準にする。

理由:

- 同じraceに対して複数の予想があり得る
- 出馬表公開直後、オッズ取得後、直前などで予想runが変わる可能性がある
- Agent別run、統括run、記事用runを区別する必要がある

race_idだけでValidation対象を決めない。

必要な追跡情報:

- `prediction_run_id`
- `race_id`
- `agent_id`
- `feature_version`
- `prediction_version`
- `racecard_snapshot_id`
- oddsの `captured_at`
- quick / official の validation type

## 6. 速報と正式の差分管理

速報結果と正式結果は差分が出る可能性がある。

差分例:

- 着順訂正
- 降着 / 失格
- 払戻訂正
- 取消 / 除外の扱い
- 人気 / オッズの時点差
- 同着の扱い

将来的には、速報Validationと正式Validationを照合する。

テーブル案:

```sql
CREATE TABLE IF NOT EXISTS result_reconciliation_runs (
  reconciliation_run_id TEXT PRIMARY KEY,
  quick_result_snapshot_id TEXT NOT NULL,
  official_validation_run_id TEXT NULL,
  race_id TEXT NOT NULL,
  status TEXT NOT NULL,
  diff_summary_json TEXT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
```

MVPでは、この差分管理は必須ではない。  
ただし設計上は分離できるようにしておく。

## 7. Article / キャラクター発話への接続

### 7.1 速報振り返り

速報振り返りは即時性を重視する。

出力例:

- 「本命は2着で複勝圏」
- 「穴印が3着に入りました」
- 「勝ち馬は無印でした」
- 「展開Agentの見立ては近かったが、指数本命は届かず」

用途:

- SNS
- 短い速報記事
- キャラクターの一言コメント
- レース直後の簡易振り返り

### 7.2 正式振り返り

正式振り返りは分析を重視する。

出力例:

- Agent別に何が当たったか
- どのFeatureが効いていたか
- 外れた理由の仮説
- 次回改善候補
- 週次成績まとめ

用途:

- レース後検証記事
- 週次レビュー
- Agent改善メモ
- 学習・改善ログ

## 8. 手動運用フロー案

### 8.1 予想前

```text
1. sync-entries
2. sync-odds
3. racecard preview
4. prediction save
5. article preview / save
```

### 8.2 レース直後

```text
1. 速報結果を取得
2. quick_result_snapshots に保存
3. quick_result_runners / quick_result_payouts に保存
4. quick_validation を実行
5. 速報振り返り素材を生成
```

### 8.3 翌週以降

```text
1. JRA-VAN正式更新を取得
2. Core DB を更新
3. official validation を実行
4. quick validation と必要に応じて差分確認
5. 正式振り返り素材を生成
6. Feature / Agent改善候補を整理
```

## 9. 実装順案

### Step 1: 設計固定

- 速報Validationと正式Validationを分ける方針を固定
- 速報テーブルの最小DDLを決める
- 速報取得元を選定する

### Step 2: 速報保存基盤

- `quick_result_snapshots`
- `quick_result_runners`
- `quick_result_payouts`
- 速報結果preview CLI

### Step 3: 速報Validation

- `quick_validation_runs`
- `quick_validation_results`
- prediction_run_id指定で当たり外れ判定
- 速報振り返りJSON生成

### Step 4: 正式更新Runbook

- レース後 `RACE` 更新手順
- `results / payouts / race_laps / race_pace_metrics` 確認
- `db-summary` と品質チェック

### Step 5: 正式振り返り

- 既存Validationを正式結果用として整理
- 週次Validation summary
- 振り返り記事input builder

## 10. MVPでやらないこと

- 速報値をCore `results` に直接保存すること
- 速報Validationを正式Validationとして扱うこと
- 自動投稿
- 買い目の本格生成
- ROI最適化
- LLMによる高度な反省文生成
- 速報と正式結果の完全自動差分解決

## 11. 現時点の推奨判断

次に進むなら、まずは速報保存基盤から着手するのが自然。

理由:

- メディア運用ではレース直後の反応が必要
- 正式Validation基盤はすでに一部存在する
- 速報をCore DBに混ぜない保存先が先に必要
- 速報保存ができれば、記事・SNS・キャラクター発話へ接続しやすい

ただし、速報取得元を決める必要がある。  
取得元は JRA-VAN 速報系 `0B12` を第一候補とする。

確認済み事項:

- `0B12`: 速報レース情報（成績確定後）
- `RA`: レース詳細
- `SE`: 馬毎レース情報
- `HR`: 払戻
- `JVRTOpen` で race_id を key にして取得できる
- 検証DBで `quick_result_snapshots / quick_result_runners / quick_result_payouts` への保存を確認済み

Core DB の `results / payouts` は正式更新用として維持し、速報結果は `quick_result_*` に保存する。
