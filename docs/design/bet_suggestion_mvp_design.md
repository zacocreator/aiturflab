# Bet Suggestion MVP Design

## 目的

買い目生成は、Prediction / Character Agent の印を記事向けに補助するための MVP 機能として扱う。

現時点では、直前オッズを前提にした期待値最適化ではなく、以下を優先する。

- 予想印から自然な買い目案を作る
- 買い目案を Prediction 層に保存する
- 記事生成へ渡せる構造にする
- オッズがある場合は参考値として表示する
- オッズ取得時点が前日または当日朝である可能性を明示する

## 責務

`bet_suggestions` は Prediction Data の一部として扱う。

実馬券購入とは分離し、記事・検証・将来の買い目Validationのための保存データとする。

## 現在のMVPルール

対象は保存済み `agent_predictions` の印。

初期実装では `index_character_agent_v0` の印を入力にする。

買い目候補:

- ワイド: ◎から相手候補へ最大3点
- 馬連: ◎ - ○ を1点
- 三連複: 印上位3頭を1点
- ◎不在時: 上位候補同士のワイド、上位3頭の三連複

点数を増やしすぎないことを優先する。

## オッズの扱い

`odds_snapshots` に同じ `race_id / bet_type / selection_key` がある場合だけ、参考オッズを付与する。

オッズは以下の理由で、記事内では参考値に留める。

- 記事公開時点では前日オッズまたは当日朝オッズになる可能性が高い
- 直前オッズと乖離する可能性がある
- MVPでは期待値最適化を行わない

記事では必ず以下のニュアンスを入れる。

```text
買い目は予想印から作るMVP案です。記事公開時点の参考オッズであり、直前オッズとは異なる可能性があります。
```

## 保存先

テーブル:

- `bet_suggestions`

主なカラム:

- `prediction_run_id`
- `race_id`
- `agent_id`
- `bet_type`
- `selection_key`
- `stake_unit`
- `confidence`
- `reason`
- `odds_reference_status`
- `odds_captured_at`
- `odds / odds_min / odds_max`
- `expected_return_note`
- `metadata_json`
- `prediction_version`

## 現在の制約

- ワイドオッズは現状の検証データでは未取得のケースがある
- 馬連・三連複は `odds_snapshots` に存在すれば参考表示できる
- 直前オッズを使った期待値フィルタは未実装
- 買い目Validationは未実装
- 購入金額配分は未実装

## 次の拡張

- `sync-odds` の券種別取得状況を整理する
- ワイドオッズが取得できる dataspec / parser を確認する
- 買い目単位の速報Validationを追加する
- 正式結果の `payouts` と `bet_suggestions` を照合する
- WordPress記事では買い目案の表示有無を記事タイプごとに切り替える
