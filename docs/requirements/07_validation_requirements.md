# Validation Requirements

## 1. 目的

本ドキュメントでは、本システムにおける Validation の要件を定義する。

Validation は、レース結果確定後に、Prediction Agent が生成した予想結果と実際のレース結果を比較し、的中率・回収率・Agent ごとの得意不得意・改善点を分析するための処理である。

本フェーズの目的は、予想結果を継続的に検証し、Feature Data、Prediction Agent、Article Generation の改善につなげるための仕組みを定義することである。

本ドキュメントでは、Validation の役割、入力データ、検証指標、保存方針、振り返り記事との関係を定義する。

---

## 2. Validation の定義

Validation とは、予想結果と実際のレース結果を比較し、予想の妥当性や改善点を評価する処理である。

Validation は、単に的中・不的中を判定するだけではなく、以下を分析する。

- どの Prediction Agent が当てたか
- どの印が有効だったか
- どの条件で強かったか
- どの条件で弱かったか
- 高評価馬がなぜ来たか
- 高評価馬がなぜ来なかったか
- 低評価馬がなぜ走ったか
- Feature や予想ロジックに改善余地があるか

Validation は、競馬メディアの振り返り記事や、次回以降の予想改善のために利用する。

---

## 3. Validation の基本思想

本システムでは、予想精度を最初から最大化することよりも、継続的に予想結果を蓄積し、傾向を分析できる状態を重視する。

Validation では、以下を重視する。

- 予想結果を保存し、あとから検証できること
- Agent ごとの得意条件・苦手条件を把握できること
- 的中率だけでなく回収率も評価できること
- 外れた理由を分析できること
- Feature や Agent の改善につなげられること
- 振り返り記事の素材として使えること

Validation は、予想屋さんたちの反省会であり、次の予想のための学習材料である。

---

## 4. Validation の対象範囲

Validation は、以下を対象とする。

- Prediction Data とレース結果の比較
- Agent ごとの的中判定
- 統括予想の的中判定
- 印ごとの成績分析
- 的中率の算出
- 回収率の算出
- 人気別成績の分析
- 条件別成績の分析
- Agent ごとの得意不得意の分析
- 振り返り記事用の分析素材生成

Validation は、以下を対象外とする。

- Raw Data の取得
- Core Database の構築
- Feature Data の生成
- Prediction Agent の予想生成
- 記事本文の生成
- WordPress 投稿
- UI設計
- インフラ設計

---

## 5. 入力データ

Validation は、主に以下を入力として利用する。

- Core Database のレース結果
- Core Database の払戻情報
- Prediction Data
- Agent ごとの予想結果
- 統括さんの最終予想
- 使用された Feature Version
- 使用された Prediction Version
- 対象レース情報
- 出走馬情報
- オッズ情報
- 払戻情報

Validation は、Raw Data を直接参照しないことを原則とする。

必要な結果情報は Core Database を通じて参照し、予想情報は Prediction Data を通じて参照する。

---

## 6. 出力データ

Validation は、以下のような検証結果を出力する。

### 6.1 レース単位の検証結果

- race_id
- validation_run_id
- target_prediction_version
- target_feature_version
- validated_at
- race_result_summary
- hit_summary
- return_summary
- validation_comment

### 6.2 Agent 単位の検証結果

- race_id
- agent_id
- prediction_version
- hit_flag
- top_pick_finish_position
- top_pick_popularity
- top_pick_odds
- mark_hit_summary
- return_rate
- validation_comment

### 6.3 出走馬単位の検証結果

- race_id
- horse_id
- agent_id
- mark
- predicted_rank
- actual_finish_position
- popularity
- odds
- hit_flag
- evaluation_result
- validation_note

### 6.4 振り返り用素材

- 的中した予想
- 惜しかった予想
- 外れた予想
- 高評価して正解だった馬
- 高評価したが凡走した馬
- 低評価だったが好走した馬
- 次回改善ポイント
- 記事生成用コメント

---

## 7. 主な検証指標

Validation では、以下の指標を扱う。

### 7.1 的中率

予想印や買い目が実際の結果と一致した割合を評価する。

主な指標：

- 本命馬の勝率
- 本命馬の複勝率
- 印全体の複勝率
- 上位評価馬の馬券内率
- Agent ごとの的中率
- 統括予想の的中率

### 7.2 回収率

予想に基づいて馬券を購入した場合の回収率を評価する。

主な指標：

- 単勝回収率
- 複勝回収率
- 馬連回収率
- ワイド回収率
- 三連複回収率
- 三連単回収率

初期段階では、必ずしもすべての券種を対象にしない。

まずは単勝・複勝・ワイドなど、検証しやすい券種から扱ってよい。

### 7.3 印別成績

印ごとに成績を集計する。

主な指標：

- ◎ の勝率・複勝率・回収率
- ○ の勝率・複勝率・回収率
- ▲ の勝率・複勝率・回収率
- △ の勝率・複勝率・回収率
- ☆ の勝率・複勝率・回収率
- 消 の好走率

### 7.4 Agent 別成績

Prediction Agent ごとの成績を集計する。

主な指標：

- Agent ごとの的中率
- Agent ごとの回収率
- Agent ごとの本命成績
- Agent ごとの穴馬成績
- Agent ごとの消し馬精度
- Agent ごとの得意条件
- Agent ごとの苦手条件

### 7.5 条件別成績

レース条件ごとに成績を集計する。

主な条件：

- 競馬場
- 距離
- 芝・ダート
- 馬場状態
- クラス
- 頭数
- 人気帯
- 枠順
- 脚質
- ペース
- 季節

これにより、各 Agent がどの条件で強いか、弱いかを把握する。

---

## 8. 的中判定ルール

Validation では、予想結果と実際の結果を比較し、的中判定を行う。

### 8.1 単勝的中

本命馬または指定した買い目の馬が1着になった場合、単勝的中とする。

### 8.2 複勝的中

対象馬が馬券圏内に入った場合、複勝的中とする。

馬券圏内の定義は、原則として以下とする。

- 出走頭数が8頭以上: 3着以内
- 出走頭数が5〜7頭: 2着以内
- 出走頭数が4頭以下: 原則として複勝対象外

### 8.3 印的中

各 Agent の印が、レース結果に対してどの程度有効だったかを判定する。

例：

- ◎ が1着
- ◎ が馬券内
- ◎○▲ のいずれかが1着
- ◎○▲ の複数頭が馬券内
- ☆ が馬券内
- 消 が馬券内に来なかった

### 8.4 買い目的中

Prediction Data に買い目案がある場合、払戻情報と照合して的中判定を行う。

買い目検証は、買い目案が明示されている場合のみ行う。

---

## 9. 回収率計算ルール

回収率は、購入金額に対する払戻金額の割合として計算する。

```text
回収率 = 払戻金額 / 購入金額
```

検証では、買い目ごとに以下を保持する。

- bet_type
- selection
- stake
- payout
- hit_flag
- return_rate

初期段階では、仮想購入金額を一定額に固定して検証してよい。

例：

- 1点100円
- Agent ごとに同額
- 印ごとに同額
- 統括予想のみ検証

賭け金配分や資金管理ロジックは、本フェーズでは詳細定義しない。

---

## 10. Agent 改善への利用

Validation 結果は、Prediction Agent の改善に利用する。

主な利用例：

- 指数予想屋さんが強い条件を特定する
- 得意条件予想屋さんが苦手な条件を特定する
- 血統ロマン派さんの穴馬精度を検証する
- 展開予想屋さんの想定ペース精度を検証する
- レース傾向予想屋さんの傾向読みの妥当性を検証する
- 統括さんの集約ロジックを改善する

Validation は、Agent の評価ロジックを直接変更しない。

Validation は、改善のための分析材料を提供する。

---

## 11. Feature 改善への利用

Validation 結果は、Feature Data の改善にも利用する。

主な利用例：

- タイム指数の妥当性を確認する
- 距離適性スコアの有効性を確認する
- コース適性スコアの有効性を確認する
- 血統傾向 Feature の有効性を確認する
- 展開利スコアの有効性を確認する
- 欠損値処理の影響を確認する

Validation は、Feature 計算式を直接変更しない。

Validation は、Feature 改善に必要な根拠を提供する。

---

## 12. 振り返り記事との関係

Validation は、Article Generation に対して振り返り記事用の素材を提供する。

Validation の責務：

- 的中・不的中を判定する
- 予想と結果の差分を整理する
- Agent ごとの評価を整理する
- 良かった点・悪かった点を抽出する
- 振り返り記事用の要点を生成する

Article Generation の責務：

- Validation 結果を記事構成に整える
- 読者向けの本文にする
- キャラクター表現を整える
- メディア掲載形式に変換する

Validation は記事本文を最終生成しない。

---

## 13. Validation Data の保存方針

Validation 結果は、Validation Data として保存する。

保存対象は以下とする。

- validation_runs
- race_validation_results
- agent_validation_results
- horse_validation_results
- bet_validation_results

### 13.1 validation_runs

検証処理の実行単位を管理する。

主な内容：

- validation_run_id
- target_race_id
- target_prediction_version
- target_feature_version
- validation_version
- validated_at
- status
- error_message

### 13.2 race_validation_results

レース単位の検証結果を保存する。

主な内容：

- validation_run_id
- race_id
- hit_summary
- return_summary
- result_summary
- validation_comment

### 13.3 agent_validation_results

Agent 単位の検証結果を保存する。

主な内容：

- validation_run_id
- race_id
- agent_id
- hit_flag
- top_pick_finish_position
- top_pick_popularity
- mark_hit_summary
- return_rate
- validation_comment

### 13.4 horse_validation_results

出走馬単位の検証結果を保存する。

主な内容：

- validation_run_id
- race_id
- horse_id
- agent_id
- mark
- predicted_rank
- actual_finish_position
- popularity
- odds
- hit_flag
- evaluation_result

### 13.5 bet_validation_results

買い目単位の検証結果を保存する。

主な内容：

- validation_run_id
- race_id
- agent_id
- bet_type
- selection
- stake
- payout
- hit_flag
- return_rate

---

## 14. Validation Version

Validation の判定ルールや計算方法は将来的に変更される可能性がある。

そのため、Validation Data には validation_version を持たせる。

validation_version により、以下を追跡できるようにする。

- どの判定ルールで検証したか
- どの回収率計算ルールを使ったか
- どの Prediction Version を対象にしたか
- どの Feature Version を対象にしたか
- いつ検証したか

Validation Version は、Prediction Version および Feature Version と紐づけられることが望ましい。

---

## 15. 集計・レポート

Validation Data は、単発のレース検証だけでなく、期間集計や Agent 別レポートにも利用する。

主な集計例：

- 期間別成績
- 競馬場別成績
- 距離別成績
- 芝・ダート別成績
- 馬場状態別成績
- Agent 別成績
- 印別成績
- 人気帯別成績
- 穴馬成績
- 消し馬成績
- 回収率推移

これらの集計結果は、メディアコンテンツ、内部改善、Agent 調整に利用する。

---

## 16. 非機能要件

Validation は以下を満たすことを目標とする。

- Prediction Data とレース結果を照合できる
- Agent ごとに検証できる
- 統括予想を検証できる
- 印ごとに検証できる
- 買い目ごとに検証できる
- 的中率を算出できる
- 回収率を算出できる
- 条件別に集計できる
- Validation Version を管理できる
- Prediction Version と紐づけられる
- Feature Version と紐づけられる
- 振り返り記事用の素材を生成できる
- 将来的な検証指標追加に対応できる

---

## 17. 本フェーズで扱わない内容

本ドキュメントでは以下は対象外とする。

- Raw Data の保存方式
- Core Database の詳細設計
- Feature Data の生成
- Prediction Agent の評価ロジック
- Article Generation の本文生成
- WordPress 連携
- UI設計
- インフラ設計
- 実際の資金管理
- 実馬券購入

これらは後続フェーズ、または別途仕様で定義する。

---

## Appendix

関連する要件定義ドキュメントは以下とする。

- 00_project_overview.md
- 01_data_acquisition_requirements.md
- 02_raw_data_requirements.md
- 03_core_database_requirements.md
- 04_feature_requirements.md
- 05_prediction_agent_requirements.md
- 06_article_generation_requirements.md
