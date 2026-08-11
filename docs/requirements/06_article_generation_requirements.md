# Article Generation Requirements

## 1. 目的

本ドキュメントでは、本システムにおける Article Generation の要件を定義する。

Article Generation は、Prediction Agent が生成した予想結果・評価理由・コメント素材をもとに、競馬メディアに掲載可能な記事コンテンツへ変換するための処理である。

本フェーズの目的は、AI予想キャラクターごとの予想記事、統括記事、比較記事、レース後振り返り記事などを生成するための責務・入力・出力・記事構成を明確にすることである。

本ドキュメントでは、記事生成の役割、Prediction Agent との境界、記事種別、記事構成、キャラクター表現、保存方針、公開連携の前提を定義する。

---

## 2. Article Generation の定義

Article Generation とは、Prediction Data をもとに、読者向けの記事コンテンツを生成する処理である。

Prediction Agent が出力する評価結果やコメント素材は、そのまま記事本文として公開するのではなく、Article Generation によって記事構成・見出し・本文・キャラクター表現・メディア掲載形式に整える。

Article Generation は、予想を行う処理ではない。

Article Generation は、すでに生成された予想結果を、競馬メディア上で読みやすく、比較しやすく、継続的に提供できるコンテンツへ変換する役割を持つ。

---

## 3. Article Generation の基本思想

本システムでは、競馬予想を「当てるための情報」だけではなく、「競馬を楽しむための読み物」として提供する。

そのため、記事生成では以下を重視する。

- 予想の根拠がわかること
- 各予想キャラクターの視点の違いが伝わること
- 読者が比較して楽しめること
- 外れた場合でも読み物として成立すること
- レース後の振り返りや改善につながること
- メディアとして継続的に更新できること

Article Generation は、予想ロジックを変更せずに記事表現だけを改善できるよう、Prediction Agent とは独立させる。

---

## 4. Article Generation の対象範囲

Article Generation は、以下を対象とする。

- キャラクター別予想記事の生成
- 統括さんによる最終予想記事の生成
- 各予想屋さんの見解比較記事の生成
- 注目馬・穴馬・消し馬記事の生成
- レース後の振り返り記事の生成
- 記事タイトル・見出しの生成
- 記事本文の生成
- メディア掲載用フォーマットへの整形
- WordPress など外部CMS連携用データの生成

Article Generation は、以下を対象外とする。

- Feature Data の生成
- Prediction Agent の評価ロジック
- 予想スコアの計算
- 予想印の決定
- レース結果の取得
- 検証指標の計算
- UI設計
- インフラ設計

---

## 5. 入力データ

Article Generation は、主に以下を入力として利用する。

- 対象レース情報
- 出走馬情報
- Prediction Data
- 各 Prediction Agent の評価結果
- 統括さんの最終予想
- 各馬の評価理由
- 各馬の不安材料
- 注目馬・穴馬・消し馬情報
- キャラクター設定
- 記事テンプレート
- 公開対象レース設定
- レース結果情報（振り返り記事の場合）

Article Generation は、Raw Data を直接参照しないことを原則とする。

必要な基本情報は Core Database を通じて参照し、予想判断は Prediction Data を通じて参照する。

---

## 6. 出力データ

Article Generation は、記事コンテンツとして以下を出力する。

### 6.1 記事単位の出力

- article_id
- race_id
- article_type
- title
- slug
- summary
- body
- status
- generated_at
- article_version
- source_prediction_version
- source_feature_version

### 6.2 記事メタ情報

- 公開予定日時
- 公開対象レース
- 対象キャラクター
- 記事カテゴリ
- タグ
- アイキャッチ候補
- 関連記事
- CMS連携状態

### 6.3 CMS連携用出力

- WordPress投稿タイトル
- WordPress本文
- カテゴリ
- タグ
- カスタムフィールド
- 公開ステータス
- 投稿予約日時

Article Generation の出力は、記事として保存し、必要に応じてCMSへ連携できる形にする。

---

## 7. 記事種別

本システムでは、以下の記事種別を基本とする。

### 7.1 キャラクター別予想記事

各 Prediction Agent ごとの予想記事。

例：

- 指数予想屋さんの記事
- 得意条件予想屋さんの記事
- 血統ロマン派さんの記事
- レース傾向予想屋さんの記事
- 展開予想屋さんの記事

主な内容：

- レース概要
- エージェントの視点
- 本命馬
- 注目馬
- 穴馬
- 消し馬
- 評価理由
- 不安材料
- まとめコメント

### 7.2 統括予想記事

統括さんによる最終予想記事。

主な内容：

- レース概要
- 各予想屋さんの見解整理
- 評価が一致した馬
- 評価が割れた馬
- 最終印
- 本命理由
- 穴馬候補
- 消し材料
- 買い目案
- 総括コメント

### 7.3 見解比較記事

複数の予想屋さんの見解を比較する記事。

主な内容：

- 各予想屋さんの本命比較
- 高評価が集中した馬
- 評価が割れた馬
- 予想軸ごとの違い
- 読者向けの見どころ

### 7.4 注目馬・穴馬記事

特定の馬にフォーカスした記事。

主な内容：

- 注目馬
- 穴馬
- 人気以上に面白い馬
- 各予想屋さんの評価理由
- 狙いたい条件
- 不安材料

### 7.5 レース後振り返り記事

レース結果確定後に生成する振り返り記事。

主な内容：

- レース結果
- 予想との比較
- 的中・不的中
- 各予想屋さんの評価の妥当性
- 外れた理由
- 次回改善点
- 今後注目したい馬

---

## 8. 記事構成

記事は、記事種別ごとにテンプレートを持つ。

### 8.1 基本構成

一般的な予想記事は以下の構成を基本とする。

1. タイトル
2. リード文
3. レース概要
4. 予想方針
5. 本命馬
6. 注目馬
7. 穴馬
8. 消し馬または不安馬
9. 買い目案
10. まとめ

### 8.2 キャラクター別記事構成

キャラクター別予想記事では、各キャラクターの視点を明確にする。

例：

1. タイトル
2. キャラクターの予想方針
3. 今回重視するポイント
4. 本命馬
5. 評価理由
6. 注目馬
7. 不安材料
8. まとめコメント

### 8.3 統括記事構成

統括記事では、複数エージェントの見解を整理する。

例：

1. タイトル
2. レース概要
3. 各予想屋さんの本命一覧
4. 評価が集中した馬
5. 評価が割れた馬
6. 最終印
7. 本命理由
8. 買い目案
9. 総括コメント

### 8.4 振り返り記事構成

レース後振り返り記事では、予想結果と実際の結果を比較する。

例：

1. タイトル
2. レース結果
3. 予想印との比較
4. 的中・不的中
5. 良かった予想
6. 外れた理由
7. 各予想屋さんの反省点
8. 次回改善ポイント

---

## 9. キャラクター表現

Article Generation では、予想キャラクターごとの個性を記事に反映する。

ただし、キャラクター表現は予想ロジックとは分離する。

Prediction Agent は、評価結果とコメント素材を出力する。

Article Generation は、そのコメント素材をもとに、キャラクターごとの口調・雰囲気・記事表現を整える。

### 9.1 キャラクター表現で扱うもの

- 口調
- 記事のテンション
- 説明の粒度
- 得意な語り口
- 読者への見せ方
- コメントの言い換え

### 9.2 キャラクター表現で扱わないもの

- 予想スコアの変更
- 印の変更
- 評価理由の捏造
- Feature Data にない根拠の追加
- 事実と異なる説明

キャラクターらしさは、予想結果を歪めない範囲で表現する。

---

## 10. 記事生成時の基本ルール

### 10.1 予想結果を改変しない

Article Generation は、Prediction Data の内容を勝手に変更してはならない。

印、スコア、評価順位、本命馬、穴馬、消し馬などは、Prediction Data に基づいて記事化する。

### 10.2 根拠のない説明を追加しない

記事本文では、Prediction Agent の評価理由や Feature Data に基づかない説明を追加しない。

不明な情報は不明として扱う。

### 10.3 読み物として整える

予想結果をそのまま羅列するのではなく、読者が理解しやすい順序で整理する。

必要に応じて、見出し、箇条書き、表、短いコメントを利用する。

### 10.4 キャラクターごとの差分を出す

各キャラクターの記事では、同じ予想結果でも視点や語り口の違いが伝わるようにする。

ただし、キャラクター表現のために根拠を歪めてはならない。

### 10.5 公開対象を選択できるようにする

システム内部では全レース分の予想結果を生成しても、記事として公開する対象レースは選択できる構成とする。

公開対象は、重賞、メインレース、注目レースなどに絞ってよい。

---

## 11. 記事保存方針

生成された記事は、Article Data として保存する。

保存対象は以下とする。

- articles
- article_sections
- article_generation_runs

### 11.1 articles

記事単位の情報を保存する。

主な内容：

- article_id
- race_id
- article_type
- title
- slug
- summary
- body
- status
- generated_at
- article_version
- source_prediction_version
- source_feature_version

### 11.2 article_sections

記事内のセクション単位の情報を保存する。

主な内容：

- article_id
- section_order
- section_type
- heading
- content
- source_agent_id
- source_horse_id

### 11.3 article_generation_runs

記事生成処理の実行単位を管理する。

主な内容：

- article_generation_run_id
- target_race_id
- article_type
- generated_at
- source_prediction_version
- status
- error_message

---

## 12. 記事ステータス

記事は以下のステータスを持つ。

| ステータス | 意味 |
| --- | --- |
| draft | 下書き |
| review | 確認待ち |
| ready | 公開可能 |
| published | 公開済み |
| archived | 非公開・保管 |
| failed | 生成失敗 |

初期段階では、自動公開ではなく、draft または review として保存することを基本とする。

将来的に運用が安定した場合、自動で ready または published へ進められる構成を検討する。

---

## 13. WordPress 連携方針

Article Generation は、WordPress などの外部CMSに投稿可能な形式のデータを生成できることが望ましい。

ただし、本フェーズでは WordPress API の詳細実装は扱わない。

本フェーズで定義するのは、CMS連携に必要な出力項目までとする。

主な出力項目：

- title
- body
- excerpt
- slug
- category
- tags
- status
- published_at
- custom_fields

WordPress への実際の投稿処理、認証、API実装、投稿失敗時のリトライなどは Operation Requirements または別途連携仕様で定義する。

---

## 14. Prediction Agent との境界

Prediction Agent と Article Generation は、責務を明確に分離する。

Prediction Agent の責務：

- 予想する
- スコアを出す
- 印をつける
- 評価理由を出す
- コメント素材を出す

Article Generation の責務：

- 記事構成を作る
- 見出しを作る
- 本文として整える
- キャラクター表現を整える
- CMS掲載用形式へ変換する
- 記事ステータスを管理する

Article Generation は、Prediction Agent の判断結果を変更しない。

---

## 15. Validation との関係

Article Generation は、レース後振り返り記事を生成する際に、Validation Data を参照することがある。

ただし、的中率、回収率、印別成績などの検証指標の計算は Article Generation の責務ではない。

Validation の責務：

- レース結果をもとに予想を検証する
- 的中率を計算する
- 回収率を計算する
- Agent ごとの得意不得意を分析する
- 改善点を抽出する

Article Generation の責務：

- Validation の結果を記事として読みやすく整える

---

## 16. 非機能要件

Article Generation は以下を満たすことを目標とする。

- Prediction Data をもとに記事生成できる
- 予想結果を改変しない
- キャラクター別の記事を生成できる
- 統括記事を生成できる
- 見解比較記事を生成できる
- レース後振り返り記事を生成できる
- 記事種別ごとにテンプレートを持てる
- 記事ステータスを管理できる
- WordPress 連携用データを出力できる
- 生成元の Prediction Version を追跡できる
- 生成元の Feature Version を追跡できる
- 人間による確認・編集を挟める
- 将来的な自動公開に対応できる

---

## 17. 本フェーズで扱わない内容

本ドキュメントでは以下は対象外とする。

- Raw Data の保存方式
- Core Database の詳細設計
- Feature Data の生成
- Prediction Agent の評価ロジック
- 的中率計算
- 回収率計算
- WordPress API の詳細実装
- UI設計
- インフラ設計
- 自動実行スケジュール

これらは後続フェーズ、または別途連携仕様で定義する。

---

## Appendix

関連する要件定義ドキュメントは以下とする。

- 00_project_overview.md
- 01_data_acquisition_requirements.md
- 02_raw_data_requirements.md
- 03_core_database_requirements.md
- 04_feature_requirements.md
- 05_prediction_agent_requirements.md
