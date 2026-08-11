# Keiba Media Platform

競馬データを取得し、AI予想キャラクターによる予想、記事生成、レース後検証を行う競馬メディア基盤です。

本プロジェクトは、単なる競馬予想システムではなく、AI予想をコンテンツの中心に据えた競馬メディアを構築することを目的とします。

複数の予想エージェントが異なる視点からレースを分析し、統括エージェントがそれらを整理して最終予想を作成します。さらに、その予想結果を記事化し、レース後には検証・振り返りを行います。

---

## 現在の実装整理

現時点の実装到達点と手動運用手順は、以下を正本として確認してください。

* [現在の実装整理](docs/overview/current_implementation_review.md)
  * ここまで実装したDB、Feature、Agent、Article、Validation、Racecard / Odds の全体整理
* [手動運用Runbook](docs/operations/manual_operation_runbook.md)
  * 本体DB更新、出馬表取得、オッズ取得、preview、Prediction、Validation、Article の手動実行手順
* [速報結果取得運用](docs/operations/quick_result_update.md)
  * JRA-VAN `0B12` の速報結果を `quick_result_*` に保存し、正式Core更新と分離して扱う手順
* [週次正式結果更新手順](docs/operations/weekly_official_result_update.md)
  * JRA-VAN の正式DB更新後に Core DB を更新し、保存済み予想を正式結果で検証する手順

既存docsには初期方針や途中段階の記述も残っています。次の作業判断では、まず上記ファイルを参照してください。

---

## Project Concept

本プロジェクトでは、競馬予想を以下のように扱います。

* データを取得する
* 取得データを保存する
* 基本データベースとして整理する
* 予想に使う特徴量を生成する
* 複数の予想エージェントが予想する
* 統括エージェントが最終予想をまとめる
* 予想結果を記事化する
* レース後に予想を検証する
* 検証結果をもとに改善する

予想精度だけでなく、読者が複数の見解を比較して楽しめるメディア体験を重視します。

---

## System Layers

本システムは、以下のレイヤーで構成します。

```text
Data Acquisition
        ↓
Raw Data
        ↓
Core Database
        ↓
Feature Data
        ↓
Prediction Agent
        ↓
Article Generation
        ↓
Validation
        ↓
Operation
```

### 1. Data Acquisition

外部データソースから競馬データを取得します。

主な対象：

* レース情報
* 出走表
* レース結果
* 馬情報
* 血統情報
* 馬体重
* 調教情報
* ラップ
* 払戻
* オッズ

### 2. Raw Data

取得したデータを、取得元に近い意味を保った一次保存層として保持します。

Raw Data では、分析・指数化・予想判断は行いません。

### 3. Core Database

Raw Data をもとに、システム内で参照しやすい基本データベースを構築します。

Core Database は、競馬の基本事実を扱います。

例：

* レース
* 出走馬
* 馬
* 騎手
* 調教師
* 結果
* 血統
* 払戻
* オッズ

### 4. Feature Data

Core Database の事実情報をもとに、予想に利用する評価材料を生成します。

Feature Data は以下の3種類に分けて管理します。

```text
Result Feature
過去の1走ごとの評価
例：タイム指数

Aggregate Feature
過去データから作る傾向辞書
例：種牡馬ごとの得意条件

Runner Feature
今回のレースに出る各馬へ当てはめた特徴量
例：今回条件への適性スコア
```

### 5. Prediction Agent

Feature Data をもとに、複数の予想エージェントがそれぞれの視点で予想します。

主なエージェント：

* 指数予想屋さん
* 得意条件予想屋さん
* 血統ロマン派さん
* レース傾向予想屋さん
* 展開予想屋さん
* 統括さん

Prediction Agent は、スコア、印、評価理由、注目馬、穴馬、消し馬などを出力します。

### 6. Article Generation

Prediction Agent の出力をもとに、競馬メディアに掲載する記事を生成します。

主な記事種別：

* キャラクター別予想記事
* 統括予想記事
* 見解比較記事
* 注目馬・穴馬記事
* レース後振り返り記事

Article Generation は、予想結果を変更せず、記事として読みやすい形に整える役割を持ちます。

### 7. Validation

レース結果確定後に、予想結果を検証します。

主な検証対象：

* 的中率
* 回収率
* 印別成績
* Agent別成績
* 条件別成績
* 買い目検証
* 振り返り記事用素材

Validation は、予想屋さんたちの反省会であり、次回以降の改善材料になります。

### 8. Operation

各処理を、いつ・どの順番で・どのように実行するかを管理します。

対象：

* データ取得
* DB更新
* Feature生成
* 予想実行
* 記事生成
* 検証
* エラー対応
* 再実行
* ログ管理

---

## Directory Structure

基本的なフォルダ構成は以下です。

```text
keiba-media-platform/
├─ docs/
│  ├─ requirements/
│  ├─ design/
│  │  ├─ database/
│  │  ├─ features/
│  │  ├─ agents/
│  │  └─ articles/
│  └─ operations/
│
├─ src/
│  ├─ acquisition/
│  ├─ raw/
│  ├─ core/
│  ├─ features/
│  ├─ agents/
│  ├─ articles/
│  ├─ validation/
│  ├─ operation/
│  └─ common/
│
├─ db/
│  ├─ schema/
│  ├─ migrations/
│  └─ seeds/
│
├─ config/
├─ data/
│  ├─ samples/
│  ├─ exports/
│  └─ cache/
│
├─ scripts/
├─ tests/
├─ logs/
├─ README.md
└─ .gitignore
```

---

## Documents

要件定義は `docs/requirements/` に配置します。

```text
docs/requirements/
├─ 00_project_overview.md
├─ 01_data_acquisition_requirements.md
├─ 02_raw_data_requirements.md
├─ 03_core_database_requirements.md
├─ 04_feature_requirements.md
├─ 05_prediction_agent_requirements.md
├─ 06_article_generation_requirements.md
├─ 07_validation_requirements.md
└─ 08_operation_requirements.md
```

詳細設計は `docs/design/` に配置します。

```text
docs/design/
├─ database/
├─ features/
├─ agents/
└─ articles/
```

---

## Data Responsibility Rules

本プロジェクトでは、各データ層の責務を明確に分離します。

```text
Raw Data
取得元に近い一次保存層

Core Database
競馬の基本事実

Feature Data
事実から生成した評価材料

Prediction Data
予想エージェントの判断結果

Article Data
公開用の記事コンテンツ

Validation Data
レース後の検証結果
```

重要な境界：

* 実際に記録された事実は Core Database
* 事実から計算・評価した値は Feature Data
* 予想エージェントの判断は Prediction Data
* 記事本文は Article Data
* レース後の検証結果は Validation Data

---

## Development Policy

開発では、以下の方針を守ります。

* レイヤーごとの責務を混ぜない
* Raw Data を直接 Prediction Agent が参照しない
* Feature Data と Prediction Data を分離する
* Prediction Agent と Article Generation を分離する
* 予想結果を記事生成側で勝手に変更しない
* Version を追跡できるようにする
* 再実行できる処理として設計する
* 実データやDBファイルを Git 管理しない

---

## Version Management

以下の Version を管理対象とします。

* Feature Version
* Prediction Version
* Article Version
* Validation Version

これにより、以下を追跡できるようにします。

* どの Feature を使って予想したか
* どの予想ロジックで予想したか
* どの記事がどの予想をもとに生成されたか
* どの検証ルールで評価したか
* 再実行によって何が変わったか

---

## Initial Development Steps

初期開発では、以下の順序で進めます。

```text
1. フォルダ構成を作る
2. 要件定義ドキュメントを docs/requirements に配置する
3. README.md を整備する
4. .gitignore を作成する
5. config/local.example.yml を作成する
6. Core Database の詳細設計を作る
7. Feature Data の詳細設計を作る
8. データ取得・DB構築から実装する
```

---

## Files Not Managed by Git

以下は原則として Git 管理しません。

* 実データ
* キャッシュ
* SQLite DB
* ログ
* ローカル設定
* 外部データソース由来の大容量ファイル

例：

```text
data/raw/
data/cache/
data/exports/
logs/
*.db
*.sqlite
*.sqlite3
config/local.yml
.env
```

テスト用の小さなサンプルデータのみ `data/samples/` に配置します。

---

## Notes for Codex

Codex に実装を依頼する場合は、以下の方針を守ってください。

* 大枠のフォルダ構成は変更しない
* 各レイヤーの責務を混ぜない
* 必要なサブディレクトリは追加してよい
* 実装前に `docs/requirements/` を確認する
* DB実装前に `docs/design/database/` を確認する
* 実データや秘密情報をコードに直書きしない
* 変更が大きい場合は、先に設計ドキュメントを更新する

---

## Current Status

現在は、要件定義フェーズが完了しています。

完了済み：

* Project Overview
* Data Acquisition Requirements
* Raw Data Requirements
* Core Database Requirements
* Feature Requirements
* Prediction Agent Requirements
* Article Generation Requirements
* Validation Requirements
* Operation Requirements

次に行うこと：

* Database Schema Design
* Feature Calculation Rules
* Agent Logic Design
* Initial Implementation
