# Prediction Agent Requirements

## 1. 目的

本ドキュメントでは、本システムにおける Prediction Agent の要件を定義する。

Prediction Agent は、Feature Data を入力として、各予想キャラクターがそれぞれの専門領域に基づいて出走馬を評価し、予想結果・評価理由・記事素材を生成するための処理である。

本フェーズの目的は、各予想エージェントの役割、入力データ、出力形式、責務、統括エージェントとの関係を明確にすることである。

本ドキュメントでは、予想エージェントの構成、評価対象、出力要件、保存方針、記事生成との境界を定義する。

---

## 2. Prediction Agent の定義

Prediction Agent とは、Feature Data を参照し、特定の予想思想・評価軸に基づいて出走馬を評価する処理単位である。

本システムでは、複数の Prediction Agent を用意し、それぞれ異なる専門領域からレースを分析する。

Prediction Agent は、単に最終的な印を出すだけではなく、以下を生成する。

- 各馬の評価
- 評価スコア
- 印
- 評価理由
- 不安材料
- 注目馬
- 消し馬
- 記事生成用コメント

Prediction Agent の出力は、競馬メディアにおける予想記事・比較記事・統括記事の素材として利用する。

---

## 3. Prediction Agent の基本思想

本システムでは、単一のAIがすべてを判断するのではなく、複数の予想エージェントが異なる観点から評価を行う。

各エージェントは、同じ Feature Data を参照する場合でも、重視する特徴量や評価方法が異なる。

これにより、以下を実現する。

- 予想の視点を分ける
- キャラクターごとの個性を出す
- 読者が複数の見解を比較できる
- 統括さんが各見解を整理して最終予想を作れる
- 的中・不的中だけでなく、読み物として成立する予想コンテンツを作る

Prediction Agent は、競馬メディアの「予想家」として扱う。

---

## 4. Prediction Agent の対象範囲

Prediction Agent は、以下を対象とする。

- 対象レースに出走する各馬の評価
- 各エージェントごとのスコア算出
- 各エージェントごとの印付け
- 評価理由の生成
- 不安材料の生成
- 注目馬・穴馬・消し馬の抽出
- 統括エージェントへの評価結果の受け渡し

Prediction Agent は、以下を対象外とする。

- Feature Data の生成
- Core Database の更新
- Raw Data の更新
- 記事本文の最終生成
- WordPress投稿
- レース結果の検証
- 回収率計算

これらは後続または別フェーズで定義する。

---

## 5. Prediction Agent の全体構成

本システムでは、以下の Prediction Agent を基本構成とする。

- 指数予想屋さん
- 得意条件予想屋さん
- 血統ロマン派さん
- レース傾向予想屋さん
- 展開予想屋さん
- 統括さん

必要に応じて、将来的に以下のようなエージェントを追加できる構成とする。

- 調教予想屋さん
- オッズ妙味予想屋さん
- 穴馬探索屋さん
- 堅実派予想屋さん
- 消し馬判定屋さん

---

## 6. 各 Prediction Agent の役割

### 6.1 指数予想屋さん

指数予想屋さんは、タイム指数、近走内容、着差、上がり、レースレベルなど、数値的な能力評価を重視するエージェントである。

主な評価観点：

- 近走のタイム指数
- 過去走の安定度
- 着差評価
- 上がり評価
- レースレベル
- 近走の上昇・下降傾向

主に利用する Feature：

- runner_feature_time_index
- runner_feature_core
- result_time_index_scores

主な出力：

- 能力上位馬
- 近走内容が優秀な馬
- 指数上の本命候補
- 指数上の不安馬
- 数値的評価コメント

### 6.2 得意条件予想屋さん

得意条件予想屋さんは、今回のレース条件が各馬にどれだけ合っているかを評価するエージェントである。

主な評価観点：

- 距離適性
- コース適性
- 馬場適性
- 芝・ダート適性
- 右回り・左回り
- 季節
- ローテーション
- 休み明け
- 斤量

主に利用する Feature：

- runner_feature_condition
- runner_feature_core

主な出力：

- 今回条件が合う馬
- 条件替わりで上昇が見込める馬
- 条件不安がある馬
- 適性面の評価コメント

### 6.3 血統ロマン派さん

血統ロマン派さんは、血統背景から距離・馬場・コース・成長力・一変の可能性を評価するエージェントである。

主な評価観点：

- 父の条件傾向
- 母父の条件傾向
- 血統的な距離適性
- 血統的な馬場適性
- 血統的な成長余地
- 条件替わりによる一変の可能性
- 数字に出にくい期待値や物語性

主に利用する Feature：

- runner_feature_pedigree
- sire_condition_stats
- damsire_condition_stats

主な出力：

- 血統的に面白い馬
- 条件替わりで狙いたい馬
- 人気以上に妙味がありそうな馬
- 血統面の評価コメント

### 6.4 レース傾向予想屋さん

レース傾向予想屋さんは、同条件レースの過去傾向から、今回のレースで有利になりやすいタイプを評価するエージェントである。

主な評価観点：

- 同条件レースの傾向
- 枠順傾向
- 脚質傾向
- 人気傾向
- 荒れやすさ
- 配当傾向
- コースバイアス

主に利用する Feature：

- runner_feature_race_trend
- race_condition_stats
- course_bias_stats
- frame_bias_stats
- running_style_bias_stats

主な出力：

- 条件傾向に合う馬
- 枠順や脚質の恩恵を受けそうな馬
- 荒れる条件で狙いたい馬
- レース傾向コメント

### 6.5 展開予想屋さん

展開予想屋さんは、脚質、位置取り、隊列、ペース、枠順などからレース展開を予測し、展開利を受けそうな馬を評価するエージェントである。

主な評価観点：

- 想定ペース
- 逃げ馬候補
- 先行馬の数
- 差し・追込馬の届きやすさ
- 枠順と位置取り
- 騎手の位置取り傾向
- 展開利
- 展開不利

主に利用する Feature：

- runner_feature_pace
- runner_feature_core
- race_pace_metrics
- running_style_bias_stats

主な出力：

- 展開利を受けそうな馬
- 展開面で不利になりそうな馬
- 想定ペース
- 想定隊列
- 展開コメント

### 6.6 統括さん

統括さんは、各 Prediction Agent の評価を集約し、最終的な予想方針をまとめるエージェントである。

統括さんは、各エージェントの意見を単純平均するだけではなく、以下を整理する。

- 複数エージェントが高評価している馬
- エージェント間で評価が割れている馬
- 指数は高いが条件不安がある馬
- 条件や展開で評価を上げたい馬
- 血統や傾向から穴として面白い馬
- 消し材料が多い馬
- 最終的に本命にする馬
- 対抗・単穴・連下・穴馬

主に利用する入力：

- 各 Prediction Agent の評価結果
- 各 Prediction Agent のコメント
- 必要に応じた主要 Feature
- レース全体の文脈

主な出力：

- 最終印
- 最終評価スコア
- 本命理由
- 対抗理由
- 穴馬理由
- 消し馬理由
- 買い目案
- 統括コメント
- 記事生成用の構成素材

---

## 7. Prediction Agent の入力

Prediction Agent は、主に以下を入力として利用する。

- 対象レース情報
- 出走馬情報
- Core Database の基本情報
- Feature Data
- Result Feature
- Aggregate Feature
- Runner Feature
- 他エージェントの評価結果（統括さんのみ）

エージェントごとに参照する Feature は異なる。

Prediction Agent は、Feature Data を主な入力とし、Raw Data を直接参照しないことを原則とする。

必要な事実情報は Core Database を通じて参照する。

---

## 8. Prediction Agent の出力

各 Prediction Agent は、エージェントごとに以下の形式で予想結果を出力する。

### 8.1 レース単位の出力

- race_id
- agent_id
- agent_name
- prediction_version
- generated_at
- overall_comment
- confidence
- caution_points

### 8.2 出走馬単位の出力

- race_id
- horse_id
- agent_id
- score
- rank
- mark
- evaluation_summary
- positive_reasons
- negative_reasons
- confidence
- recommended_flag
- hidden_pick_flag
- eliminate_flag

### 8.3 記事素材としての出力

- キャラクター別コメント
- 本命馬コメント
- 注目馬コメント
- 穴馬コメント
- 消し馬コメント
- レース全体の見立て
- 読者向けの補足説明

Prediction Agent の出力は、Prediction Data として保存し、Article Generation で利用できるようにする。

---

## 9. 印の定義

各 Prediction Agent は、必要に応じて以下の印を出力する。

| 印 | 意味 |
| --- | --- |
| ◎ | 本命 |
| ○ | 対抗 |
| ▲ | 単穴 |
| △ | 連下 |
| ☆ | 穴馬 |
| 消 | 消し・低評価 |

印は、各エージェントの評価軸に基づいて付与される。

そのため、エージェントごとに印が異なってよい。

統括さんは、各エージェントの印とスコアをもとに、最終印を決定する。

---

## 10. スコアの扱い

各 Prediction Agent は、出走馬ごとにスコアを出力してよい。

スコアは、エージェント内で順位付けや印付けを行うための評価値である。

スコアは、必ずしもエージェント間で同じ意味を持つ必要はない。

たとえば、指数予想屋さんのスコアと血統ロマン派さんのスコアは、評価軸が異なるため単純比較しない。

統括さんが複数エージェントのスコアを利用する場合は、必要に応じて正規化や重み付けを行う。

スコアには、以下を含めることが望ましい。

- raw_score
- normalized_score
- rank
- confidence
- score_version

---

## 11. 評価理由の扱い

Prediction Agent は、単にスコアや印を出すだけではなく、評価理由を出力する。

評価理由は、記事生成やレース後検証で利用する。

評価理由には以下を含める。

- 高評価の理由
- 低評価の理由
- 不安材料
- 注目ポイント
- Feature に基づく根拠
- エージェント固有の見解

評価理由は、人間が読んで理解できる文章として出力する。

ただし、最終的な記事本文として整える処理は Article Generation Requirements で定義する。

---

## 12. Prediction Data の保存方針

Prediction Agent の出力は、Prediction Data として保存する。

保存対象は以下とする。

- agent_predictions
- agent_scores
- prediction_results

### agent_scores

各 Prediction Agent が出力した出走馬ごとのスコアを保存する。

主な内容：

- race_id
- horse_id
- agent_id
- raw_score
- normalized_score
- rank
- confidence
- score_version
- generated_at

### agent_predictions

各 Prediction Agent が出力した印や評価理由を保存する。

主な内容：

- race_id
- horse_id
- agent_id
- mark
- evaluation_summary
- positive_reasons
- negative_reasons
- recommended_flag
- hidden_pick_flag
- eliminate_flag
- prediction_version
- generated_at

### prediction_results

統括さんによる最終予想結果を保存する。

主な内容：

- race_id
- horse_id
- final_mark
- final_score
- final_rank
- final_reason
- bet_suggestion
- prediction_version
- generated_at

Prediction Data は、Feature Data とは分離して保存する。

Feature Data は判断材料であり、Prediction Data は判断結果である。

---

## 13. Prediction Version

Prediction Agent の評価ロジックは将来的に変更される可能性がある。

そのため、Prediction Data には prediction_version を持たせる。

prediction_version により、以下を追跡できるようにする。

- どの評価ロジックで生成されたか
- どの Feature Version を利用したか
- どのエージェント設定で生成されたか
- いつ生成されたか
- レース後検証時にどの予想を評価対象とするか

Prediction Version は、Feature Version と紐づけられることが望ましい。

---

## 14. 統括エージェントの集約方針

統括さんは、各 Prediction Agent の出力をもとに最終予想を生成する。

集約時には、以下を考慮する。

- 各エージェントのスコア
- 各エージェントの印
- 評価理由の一致・不一致
- 高評価が集中している馬
- 評価が割れている馬
- 穴として面白い馬
- 不安材料が多い馬
- 対象レースの性質
- メディアコンテンツとしての面白さ

統括さんは、単純な多数決だけでなく、レースの文脈に応じた整理を行う。

たとえば、

- 指数はA馬が上位だが、展開はB馬に向く
- 血統面ではC馬が面白い
- レース傾向的には内枠先行馬が有利
- 最終的にはB馬を本命にする

といった形で、複数エージェントの見解を統合する。

---

## 15. Article Generation との境界

Prediction Agent は、記事生成に利用できる素材を出力する。

ただし、Prediction Agent は最終的な記事本文を生成する責務は持たない。

Prediction Agent の責務：

- 評価結果を出す
- 評価理由を出す
- キャラクターらしいコメント素材を出す
- 統括用の判断材料を出す

Article Generation の責務：

- 記事構成を作る
- 見出しを作る
- 本文として整える
- キャラクターの口調を整える
- メディア掲載用のフォーマットにする
- WordPress投稿用の形式に変換する

この境界により、予想ロジックとメディア表現を分離する。

---

## 16. 非機能要件

Prediction Agent は以下を満たすことを目標とする。

- Feature Data を入力として利用できる
- Raw Data を直接参照しない
- エージェントごとに独立して実行できる
- エージェントごとにスコア・印・理由を出力できる
- 統括さんが各エージェントの結果を集約できる
- Prediction Version を管理できる
- 使用した Feature Version を追跡できる
- レース後検証に利用できる形で保存できる
- 新しいエージェントを追加しやすい
- 記事生成に利用できるコメント素材を出力できる

---

## 17. 本フェーズで扱わない内容

本ドキュメントでは以下は対象外とする。

- Raw Data の保存方式
- Core Database の詳細設計
- Feature Data の計算式詳細
- 機械学習モデルの詳細
- 記事本文生成
- WordPress連携
- UI設計
- インフラ設計
- レース後検証ロジック
- 回収率計算

これらは後続フェーズで定義する。

---

## Appendix

関連する要件定義ドキュメントは以下とする。

- 00_project_overview.md
- 01_data_acquisition_requirements.md
- 02_raw_data_requirements.md
- 03_core_database_requirements.md
- 04_feature_requirements.md
