# Core Database Schema Design

## 1. 目的

本ドキュメントでは、本システムにおける Core Database の物理設計案を定義する。

Core Database は、Raw Data をもとに、競馬の基本事実をシステム内で参照・検索・集計しやすい形に整理したデータベース層である。

本ドキュメントは、実装前の v0.1 設計案として作成する。

実際に外部データソースから取得可能な項目や、既存の JRA-VAN / JV-Link 取り込み状況に応じて、後続フェーズで調整する。

---

## 2. 設計方針

Core Database では、以下を基本方針とする。

- 実際に記録された競馬の事実を保存する
- Feature や Prediction に相当する評価値は保存しない
- Raw Data から再構築できることを目指す
- レース、出走、馬、結果、血統、騎手、調教師、調教、払戻、オッズを分離して管理する
- 各テーブルは可能な限り race_id / horse_id を軸に関連づける
- 後続の Feature Data 生成で使いやすい構造にする
- 取得元データとの差分に対応できるよう UPSERT を前提とする

---

## 3. Core Database と Feature Data の境界

Core Database は「記録された事実」を扱う。

Feature Data は「事実から計算・評価した値」を扱う。

例：

| データ | 保存先 |
| --- | --- |
| レース日 | Core Database |
| 競馬場 | Core Database |
| 距離 | Core Database |
| 馬場状態 | Core Database |
| 走破タイム | Core Database |
| 着順 | Core Database |
| 上がり3F | Core Database |
| 血統 | Core Database |
| タイム指数 | Feature Data |
| 距離適性スコア | Feature Data |
| 種牡馬ごとの条件傾向 | Feature Data |
| 予想印 | Prediction Data |

---

## 4. 想定テーブル一覧

Core Database では、以下のテーブルを想定する。

| テーブル名 | 内容 |
| --- | --- |
| races | レース基本情報 |
| race_entries | 出走馬情報 |
| results | レース結果 |
| horses | 馬基本情報 |
| pedigree_ancestors | 血統・祖先情報 |
| jockeys | 騎手情報 |
| trainers | 調教師情報 |
| courses | 競馬場・コース情報 |
| body_weights | 馬体重情報 |
| workouts | 調教情報 |
| race_laps | ラップ情報 |
| race_pace_metrics | レースペース情報 |
| payouts | 払戻情報 |
| odds_snapshots | オッズ時系列情報 |

---

## 5. テーブル定義

## 5.1 races

レース基本情報を保持する。

### 主な用途

- 対象レースの特定
- 条件別集計
- Feature 生成
- Prediction Agent 入力
- Article Generation 入力

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| race_id | TEXT | yes | レースID |
| race_date | DATE | yes | レース日 |
| course_id | TEXT | no | 競馬場ID |
| course_name | TEXT | yes | 競馬場名 |
| race_no | INTEGER | yes | レース番号 |
| race_name | TEXT | no | レース名 |
| grade | TEXT | no | グレード |
| race_class | TEXT | no | クラス |
| surface | TEXT | no | 芝 / ダート / 障害 |
| distance | INTEGER | no | 距離 |
| turn | TEXT | no | 右 / 左 / 直線 |
| weather | TEXT | no | 天候 |
| track_condition | TEXT | no | 馬場状態 |
| start_time | TEXT | no | 発走時刻 |
| field_size | INTEGER | no | 出走頭数 |
| source | TEXT | no | データソース |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (race_id)
```

### インデックス案

```text
INDEX (race_date)
INDEX (course_name, race_date)
INDEX (surface, distance)
INDEX (course_name, surface, distance, track_condition)
```

### UPSERT条件

```text
race_id
```

---

## 5.2 race_entries

出走馬情報を保持する。

レース結果確定前の出走情報を中心に扱う。

### 主な用途

- 出走表表示
- Prediction Agent 入力
- Runner Feature 生成

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| race_id | TEXT | yes | レースID |
| horse_id | TEXT | yes | 馬ID |
| frame_no | INTEGER | no | 枠番 |
| horse_no | INTEGER | no | 馬番 |
| horse_name | TEXT | no | 馬名 |
| sex | TEXT | no | 性別 |
| age | INTEGER | no | 年齢 |
| jockey_id | TEXT | no | 騎手ID |
| jockey_name | TEXT | no | 騎手名 |
| trainer_id | TEXT | no | 調教師ID |
| trainer_name | TEXT | no | 調教師名 |
| carried_weight | REAL | no | 斤量 |
| body_weight | INTEGER | no | 馬体重 |
| body_weight_diff | INTEGER | no | 馬体重増減 |
| blinkers | TEXT | no | ブリンカー等 |
| entry_status | TEXT | no | 出走 / 取消 / 除外 |
| source | TEXT | no | データソース |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (race_id, horse_id)
```

### 外部キー

```text
race_id -> races.race_id
horse_id -> horses.horse_id
jockey_id -> jockeys.jockey_id
trainer_id -> trainers.trainer_id
```

### インデックス案

```text
INDEX (horse_id)
INDEX (jockey_id)
INDEX (trainer_id)
INDEX (race_id, horse_no)
```

### UPSERT条件

```text
race_id, horse_id
```

---

## 5.3 results

レース結果を保持する。

### 主な用途

- 過去走参照
- Result Feature 生成
- Validation
- 条件別成績集計

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| race_id | TEXT | yes | レースID |
| horse_id | TEXT | yes | 馬ID |
| finish_position | INTEGER | no | 着順 |
| finish_position_raw | TEXT | no | 中止・取消等を含む着順表記 |
| finish_time | TEXT | no | 走破タイム表記 |
| finish_seconds | REAL | no | 走破タイム秒換算 |
| margin | TEXT | no | 着差表記 |
| corner_order | TEXT | no | 通過順 |
| last3f | REAL | no | 上がり3F |
| popularity | INTEGER | no | 人気 |
| win_odds | REAL | no | 単勝オッズ |
| result_status | TEXT | no | 完走 / 中止 / 取消 / 除外 |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (race_id, horse_id)
```

### 外部キー

```text
race_id -> races.race_id
horse_id -> horses.horse_id
```

### インデックス案

```text
INDEX (horse_id)
INDEX (race_id, finish_position)
INDEX (popularity)
INDEX (win_odds)
```

### UPSERT条件

```text
race_id, horse_id
```

---

## 5.4 horses

馬基本情報を保持する。

### 主な用途

- 馬の識別
- 過去走紐づけ
- 血統参照
- Article Generation 入力

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| horse_id | TEXT | yes | 馬ID |
| horse_name | TEXT | yes | 馬名 |
| sex | TEXT | no | 性別 |
| birth_date | DATE | no | 生年月日 |
| birth_year | INTEGER | no | 生年 |
| coat_color | TEXT | no | 毛色 |
| affiliation | TEXT | no | 所属 |
| owner_name | TEXT | no | 馬主 |
| breeder_name | TEXT | no | 生産者 |
| sire_id | TEXT | no | 父馬ID |
| sire_name | TEXT | no | 父馬名 |
| dam_id | TEXT | no | 母馬ID |
| dam_name | TEXT | no | 母馬名 |
| damsire_id | TEXT | no | 母父馬ID |
| damsire_name | TEXT | no | 母父馬名 |
| source | TEXT | no | データソース |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (horse_id)
```

### インデックス案

```text
INDEX (horse_name)
INDEX (sire_id)
INDEX (dam_id)
INDEX (damsire_id)
```

### UPSERT条件

```text
horse_id
```

---

## 5.5 pedigree_ancestors

血統・祖先情報を保持する。

### 主な用途

- 血統 Feature 生成
- 種牡馬・母父傾向集計
- 血統ロマン派さんの入力

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| horse_id | TEXT | yes | 対象馬ID |
| ancestor_id | TEXT | no | 祖先馬ID |
| ancestor_name | TEXT | yes | 祖先馬名 |
| generation | INTEGER | no | 世代 |
| relation_type | TEXT | no | 父 / 母 / 母父など |
| position_code | TEXT | no | 血統表上の位置 |
| source | TEXT | no | データソース |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー案

```text
PRIMARY KEY (horse_id, position_code)
```

### 外部キー

```text
horse_id -> horses.horse_id
```

### インデックス案

```text
INDEX (ancestor_id)
INDEX (ancestor_name)
INDEX (generation)
INDEX (relation_type)
```

### UPSERT条件

```text
horse_id, position_code
```

---

## 5.6 jockeys

騎手情報を保持する。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| jockey_id | TEXT | yes | 騎手ID |
| jockey_name | TEXT | yes | 騎手名 |
| affiliation | TEXT | no | 所属 |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (jockey_id)
```

---

## 5.7 trainers

調教師情報を保持する。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| trainer_id | TEXT | yes | 調教師ID |
| trainer_name | TEXT | yes | 調教師名 |
| affiliation | TEXT | no | 所属 |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (trainer_id)
```

---

## 5.8 courses

競馬場・コース情報を保持する。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| course_id | TEXT | yes | 競馬場ID |
| course_name | TEXT | yes | 競馬場名 |
| location | TEXT | no | 所在地 |
| turf_direction | TEXT | no | 芝コース回り |
| dirt_direction | TEXT | no | ダートコース回り |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (course_id)
```

---

## 5.9 body_weights

馬体重情報を保持する。

race_entries に最新の馬体重を保持してもよいが、履歴として分離する。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| race_id | TEXT | yes | レースID |
| horse_id | TEXT | yes | 馬ID |
| body_weight | INTEGER | no | 馬体重 |
| body_weight_diff | INTEGER | no | 前走比 |
| announced_at | DATETIME | no | 発表日時 |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (race_id, horse_id)
```

### インデックス案

```text
INDEX (horse_id)
INDEX (announced_at)
```

---

## 5.10 workouts

調教情報を保持する。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| workout_id | TEXT | yes | 調教ID |
| horse_id | TEXT | yes | 馬ID |
| workout_date | DATE | yes | 調教日 |
| location | TEXT | no | 調教場所 |
| course_type | TEXT | no | 坂路 / ウッド / 芝 / ダート等 |
| distance | INTEGER | no | 調教距離 |
| time_total | REAL | no | 全体時計 |
| lap_1f | REAL | no | 1F時計 |
| lap_2f | REAL | no | 2F時計 |
| lap_3f | REAL | no | 3F時計 |
| lap_4f | REAL | no | 4F時計 |
| comment | TEXT | no | コメント |
| source | TEXT | no | データソース |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (workout_id)
```

### インデックス案

```text
INDEX (horse_id, workout_date)
INDEX (workout_date)
```

---

## 5.11 race_laps

レースラップ情報を保持する。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| race_id | TEXT | yes | レースID |
| lap_index | INTEGER | yes | ラップ順 |
| lap_distance | INTEGER | no | 区間距離 |
| lap_time | REAL | no | ラップタイム |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (race_id, lap_index)
```

### 外部キー

```text
race_id -> races.race_id
```

---

## 5.12 race_pace_metrics

レースペース情報を保持する。

ここでは、取得データまたはCore上の基本的なレースペース事実のみを扱う。

高度なペース評価スコアは Feature Data に置く。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| race_id | TEXT | yes | レースID |
| first_3f | REAL | no | 前半3F |
| first_4f | REAL | no | 前半4F |
| last_3f | REAL | no | 後半3F |
| last_4f | REAL | no | 後半4F |
| pace_label_raw | TEXT | no | 取得元上のペース表記がある場合 |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (race_id)
```

---

## 5.13 payouts

払戻情報を保持する。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| race_id | TEXT | yes | レースID |
| bet_type | TEXT | yes | 券種 |
| combination | TEXT | yes | 的中組み合わせ |
| payout | INTEGER | no | 払戻金 |
| popularity | INTEGER | no | 人気順 |
| created_at | DATETIME | yes | 作成日時 |
| updated_at | DATETIME | yes | 更新日時 |

### 主キー

```text
PRIMARY KEY (race_id, bet_type, combination)
```

### インデックス案

```text
INDEX (race_id)
INDEX (bet_type)
```

---

## 5.14 odds_snapshots

オッズの時系列情報を保持する。

### カラム案

| カラム名 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| race_id | TEXT | yes | レースID |
| horse_id | TEXT | yes | 馬ID |
| bet_type | TEXT | yes | 券種 |
| odds | REAL | no | オッズ |
| popularity | INTEGER | no | 人気 |
| captured_at | DATETIME | yes | 取得日時 |
| source | TEXT | no | データソース |
| created_at | DATETIME | yes | 作成日時 |

### 主キー

```text
PRIMARY KEY (race_id, horse_id, bet_type, captured_at)
```

### インデックス案

```text
INDEX (race_id, captured_at)
INDEX (horse_id)
INDEX (bet_type)
```

---

## 6. 共通カラム方針

多くのテーブルで以下のカラムを持つ。

| カラム名 | 説明 |
| --- | --- |
| source | データソース |
| created_at | レコード作成日時 |
| updated_at | レコード更新日時 |

ただし、時系列データやログ的データでは `updated_at` を持たず、追記のみとする場合がある。

---

## 7. ID設計方針

## 7.1 race_id

race_id は、レースを一意に識別するIDとする。

候補：

```text
YYYYMMDD + course_code + race_no
```

または、外部データソースが持つレースIDを利用する。

## 7.2 horse_id

horse_id は、外部データソースが持つ馬IDを優先する。

外部IDが取得できない場合、暫定的に馬名・生年などを組み合わせる方法も検討するが、同名馬リスクがあるため原則避ける。

## 7.3 jockey_id / trainer_id

騎手ID・調教師IDは、外部データソースのIDを優先する。

取得できない場合は、名前ベースで暫定管理する可能性がある。

---

## 8. 更新・UPSERT方針

Core Database は、Raw Data から更新される。

各テーブルは主キーまたは一意キーをもとに UPSERT する。

基本方針：

- 同じレコードは重複登録しない
- 新しい情報が取得された場合は更新する
- レース前後で変化する情報に対応する
- 結果確定後に results / payouts / race_laps を更新する
- 馬体重発表後に body_weights / race_entries を更新する
- オッズは時系列データとして追記する

---

## 9. Core Database で扱わないもの

以下は Core Database には保存しない。

- タイム指数
- 近走評価スコア
- 距離適性スコア
- コース適性スコア
- 馬場適性スコア
- 血統適性スコア
- 展開利スコア
- 種牡馬ごとの得意条件
- 騎手ごとのコース傾向
- Agent スコア
- 予想印
- 買い目
- 記事本文
- 検証結果

これらは Feature Data、Prediction Data、Article Data、Validation Data に分離する。

---

## 10. 未確定事項

本ドキュメントは v0.1 の想定設計であり、以下は今後確認・調整する。

- 実際に取得できる JV-Link / JRA-VAN 項目との対応
- 既存 SQLite DB の現行テーブルとの対応
- race_id / horse_id の正式な採番方針
- jockeys / trainers / courses を独立テーブル化する優先度
- workouts のカラム粒度
- race_pace_metrics を Core に置く範囲
- odds_snapshots の取得頻度
- nullable の詳細ルール
- index の最適化
- migration 方針
- SQLite 前提でよいか、将来的に PostgreSQL へ移行するか

---

## 11. 次に作成するドキュメント

本ドキュメントの次に、以下を作成する。

- feature_schema.md
- prediction_schema.md
- time_index_rules.md
- condition_feature_rules.md
- pedigree_feature_rules.md
