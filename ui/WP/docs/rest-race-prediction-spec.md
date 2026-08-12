# Race Prediction REST投稿仕様書

この文書は、**別プロジェクトのCodexエージェントにそのまま渡して使うための指示書** を兼ねています。

最終更新: 2026-07-24

この文書は、`race_prediction` 投稿をWordPress REST API経由で自動投稿するための実運用仕様です。
対象テーマ実装は `wp-content/themes/ai-keiba-lab` です。

## 1. 目的

- `race_prediction` を外部システムから自動作成・更新する
- 予想印、結果、買い目を構造化データとして保存する
- フロント表示は新形式metaを正とし、旧形式metaは互換読取のみとする

## 1.1 Codex向け前提

この仕様書の想定フローは以下です。

1. 別プロジェクトのCodexがレース予想データと記事本文を生成する
2. Codexが WordPress REST API を使って `race_prediction` 投稿を作成または更新する
3. 同一投稿について、レース前は予想データ、レース後は結果データを追記更新する

このCodexは、**区切り文字形式の旧metaを使ってはいけません**。
必ずこの文書の **新形式meta** を使ってください。

## 1.2 Codexへの実行指示

別プロジェクトのCodexには、少なくとも以下を守らせてください。

- `race_prediction` のREST投稿では、新形式metaのみ送信する
- `picks/results/bets` は配列を作ってからJSON文字列へ変換して送る
- 投稿作成前に、同レース・同ライターの既存投稿有無を確認する
- 既存投稿がある場合は新規作成ではなく更新する
- `race_status` を機械判定用、`race_status_label` を表示用として分離する
- レース前更新では `results_json` を空配列にする
- 結果確定更新では `race_status=finalized` に変更する
- JSON文字列は必ず妥当なUTF-8 JSONにする
- 数値項目は数値で組んでからJSON化する
- 投稿失敗時はレスポンス本文を必ず記録する

## 1.3 Codexに渡す依頼文テンプレート

以下を別プロジェクトのCodexにそのまま渡して構いません。

```text
あなたは race_prediction 投稿を WordPress REST API 経由で作成・更新する担当です。

必ず E:\\ai-keibalab wp\\docs\\rest-race-prediction-spec.md の仕様に従ってください。

要件:
- 投稿タイプは race_prediction
- 旧形式metaは使わない
- picks/results/bets は JSON配列を作り、metaには JSON文字列として保存する
- 同一レース・同一ライターの既存投稿があれば更新、なければ新規作成
- レース前は race_status=published
- 結果確定後は race_status=finalized
- 送信payloadとAPIレスポンスを必ず記録する
```

## 2. 対象エンドポイント

投稿作成:

```text
POST /wp-json/wp/v2/race_prediction
```

投稿更新:

```text
POST /wp-json/wp/v2/race_prediction/{post_id}
```

取得:

```text
GET /wp-json/wp/v2/race_prediction/{post_id}
```

一覧取得:

```text
GET /wp-json/wp/v2/race_prediction
```

## 3. 認証

推奨は WordPress Application Passwords です。

- WordPress管理画面でREST投稿用ユーザーを作成
- そのユーザーに `race_prediction` の投稿権限を付与
- アプリケーションパスワードを発行
- Basic認証で送信

例:

```http
Authorization: Basic base64(username:application-password)
```

補足:

- 本番では専用ユーザーを分けること
- 通信はHTTPS前提

## 3.1 Codexが事前に受け取るべき環境情報

Codexには以下を事前に渡してください。

- `WP_BASE_URL`
  - 例: `https://example.com`
- `WP_REST_USER`
- `WP_APPLICATION_PASSWORD`
- 必要なら対象ライターの `character` 投稿ID対応表
- 必要なら会場名・グレード・券種の許容値一覧

## 3.2 Codex側で持つべき定数

以下のような定数化を推奨します。

```json
{
  "race_status": ["scheduled", "published", "finalized"],
  "pick_types": ["honmei", "taikou", "tannan", "renka", "ana"],
  "bet_types": ["win", "place", "quinella", "exacta", "wide", "trio", "trifecta"],
  "bet_results": ["pending", "hit", "miss"]
}
```

## 4. 投稿本体フィールド

RESTの標準投稿フィールドも使います。

必須推奨:

- `title`
- `status`
- `excerpt`
- `meta`

任意:

- `content`
- `featured_media`

Codexが生成する本文の基本方針:

- `title` は `日付 + 会場 + R番号 + レース名` を基本形にする
- `excerpt` は予想要約を 40-120文字程度で作る
- `content` は空でもよいが、運用上は記事本文を入れることを推奨
- 本文とmetaで意味が重複してもよい
- フロントの主要UIは meta を正として描画される

例:

```json
{
  "title": "7月24日 札幌11R 札幌記念",
  "status": "publish",
  "excerpt": "AI競馬研究部による札幌記念の予想です。",
  "content": "",
  "featured_media": 123,
  "meta": {}
}
```

## 5. meta保存方針

### 5.1 基本方針

- 単一値は `1項目 = 1meta`
- 繰り返しデータは `JSON文字列` を1metaで保持
- 表示文言と判定値は分離

### 5.2 重要注意

現行実装では、以下3項目は **REST上も string 型** です。

- `_aikl_race_picks_json`
- `_aikl_race_results_json`
- `_aikl_race_bets_json`

つまり、RESTでは「JSON配列そのもの」ではなく、**JSON文字列** を送ってください。

正しい例:

```json
{
  "meta": {
    "_aikl_race_picks_json": "[{\"sort\":1,\"type\":\"honmei\"}]"
  }
}
```

誤り:

```json
{
  "meta": {
    "_aikl_race_picks_json": [
      { "sort": 1, "type": "honmei" }
    ]
  }
}
```

## 6. meta一覧

### 6.1 基本meta

| meta key | 型 | 必須 | 説明 |
|---|---:|---:|---|
| `_aikl_linked_character_id` | integer | 推奨 | ライターとなる `character` 投稿ID |
| `_aikl_race_date` | string | 必須 | `YYYY-MM-DD` |
| `_aikl_race_grade` | string | 任意 | `G1`, `G2`, `G3`, `OP` など |
| `_aikl_race_venue` | string | 必須 | 例: `東京`, `札幌` |
| `_aikl_race_number` | string | 必須 | 例: `11R` |
| `_aikl_race_surface` | string | 必須 | `芝`, `ダート`, `障害` |
| `_aikl_race_distance` | string | 必須 | 例: `1800m` |
| `_aikl_race_post_time` | string | 推奨 | `HH:MM` |
| `_aikl_race_weather` | string | 任意 | 例: `晴` |
| `_aikl_race_track_condition` | string | 任意 | 例: `良`, `稍重` |
| `_aikl_race_runner_count` | integer | 任意 | 出走頭数 |
| `_aikl_race_pace` | string | 任意 | `スロー`, `ミドル`, `ハイ` |
| `_aikl_race_status` | string | 必須 | `scheduled`, `published`, `finalized` |
| `_aikl_race_status_label` | string | 推奨 | 例: `予想公開中`, `結果確定` |
| `_aikl_race_update_time` | string | 任意 | 例: `2026-07-24 08:45` |
| `_aikl_race_notice` | string | 任意 | バナー文言 |
| `_aikl_race_confidence_summary` | string | 任意 | 自信度説明 |
| `_aikl_race_confidence_score` | integer | 推奨 | 0-100 |
| `_aikl_race_commentary` | string | 任意 | ひとこと |
| `_aikl_race_review` | string | 任意 | 見どころ / 振り返り |
| `_aikl_race_conclusion` | string | 任意 | 結論 |

### 6.2 JSON meta

| meta key | 型 | 必須 | 説明 |
|---|---:|---:|---|
| `_aikl_race_picks_json` | string(JSON) | 必須推奨 | 予想印一覧 |
| `_aikl_race_results_json` | string(JSON) | 結果確定後推奨 | レース結果一覧 |
| `_aikl_race_bets_json` | string(JSON) | 推奨 | 買い目一覧 |

## 7. JSONスキーマ

### 7.1 `_aikl_race_picks_json`

JSON文字列にする前の構造:

```json
[
  {
    "sort": 1,
    "type": "honmei",
    "label": "本命",
    "mark": "◎",
    "horse_number": "3",
    "horse_name": "サンプルホース",
    "comment": "末脚の安定感を評価",
    "confidence_code": "high",
    "confidence_percent": 82,
    "scores": {
      "total": 82,
      "index": 75,
      "bloodline": 68,
      "pace": 88,
      "training": 70
    }
  }
]
```

推奨 `type`:

- `honmei`
- `taikou`
- `tannan`
- `renka`
- `ana`

推奨 `confidence_code`:

- `high`
- `mid`
- `low`

### 7.2 `_aikl_race_results_json`

```json
[
  {
    "place": 1,
    "horse_number": "3",
    "horse_name": "サンプルホース",
    "popular": 1,
    "odds": 2.8,
    "mark": "◎"
  }
]
```

### 7.3 `_aikl_race_bets_json`

```json
[
  {
    "sort": 1,
    "type": "win",
    "type_label": "単勝",
    "ticket": "3",
    "stake": 1000,
    "result": "hit",
    "result_label": "的中",
    "payout": 2800,
    "comment": "本命を信頼"
  }
]
```

推奨 `type`:

- `win`
- `place`
- `quinella`
- `exacta`
- `wide`
- `trio`
- `trifecta`

推奨 `result`:

- `pending`
- `hit`
- `miss`

## 8. 運用ルール

### 8.1 予想公開前

- `_aikl_race_status = "scheduled"`
- `_aikl_race_status_label = "準備中"` など
- `_aikl_race_results_json = "[]"`

Codex実行ルール:

- まだ予想が固まっていない場合は投稿を作らないか、`scheduled` にする
- ダミー印で埋めない

### 8.2 予想公開中

- `_aikl_race_status = "published"`
- `_aikl_race_status_label = "予想公開中"`
- `_aikl_race_picks_json` を必ずセット

Codex実行ルール:

- 最低1件以上の pick を入れる
- ライター紐付けを必ず入れる
- `confidence_score` と `confidence_summary` を可能な限り入れる

### 8.3 結果確定後

- `_aikl_race_status = "finalized"`
- `_aikl_race_status_label = "結果確定"`
- `_aikl_race_results_json` をセット
- `_aikl_race_bets_json` は `result`, `payout` を含めて更新
- `_aikl_race_notice` に確定告知文を入れる

Codex実行ルール:

- 予想時の投稿IDを使って上書き更新する
- 新規投稿を増やさない
- `results_json` と `bets_json` を更新する
- 必要に応じて `review` と `conclusion` を結果版に差し替える

## 9. 推奨バリデーション

投入側で最低限チェックすること:

- `_aikl_race_date` は `YYYY-MM-DD`
- `_aikl_race_status` は許可値のみ
- `_aikl_race_confidence_score` は `0-100`
- `_aikl_race_runner_count` は `0以上`
- `picks_json` は配列
- 各 pick に `sort`, `horse_name`
- 結果確定時は `results_json` を空にしない

Codex側では、REST送信前に次の順でチェックしてください。

1. payload がJSONとして妥当
2. `meta` が存在する
3. `picks/results/bets` 用metaが JSON文字列 になっている
4. `race_status` が許可値に含まれる
5. `linked_character_id` が空でない
6. `race_date`, `race_venue`, `race_number` が埋まっている

## 10. 投稿サンプル

```json
{
  "title": "7月24日 札幌11R 札幌記念",
  "status": "publish",
  "excerpt": "AI競馬研究部による札幌記念の予想です。",
  "meta": {
    "_aikl_linked_character_id": 11,
    "_aikl_race_date": "2026-07-24",
    "_aikl_race_grade": "G2",
    "_aikl_race_venue": "札幌",
    "_aikl_race_number": "11R",
    "_aikl_race_surface": "芝",
    "_aikl_race_distance": "2000m",
    "_aikl_race_post_time": "15:45",
    "_aikl_race_weather": "晴",
    "_aikl_race_track_condition": "良",
    "_aikl_race_runner_count": 16,
    "_aikl_race_pace": "ミドル",
    "_aikl_race_status": "published",
    "_aikl_race_status_label": "予想公開中",
    "_aikl_race_update_time": "2026-07-24 08:45",
    "_aikl_race_notice": "AI予想データ更新済み",
    "_aikl_race_confidence_summary": "ペース想定と中距離適性を重視した予想です。",
    "_aikl_race_confidence_score": 82,
    "_aikl_race_commentary": "末脚の持続力を評価。",
    "_aikl_race_review": "見どころは4角の位置取りです。",
    "_aikl_race_conclusion": "本命は3番。相手は7番中心。",
    "_aikl_race_picks_json": "[{\"sort\":1,\"type\":\"honmei\",\"label\":\"本命\",\"mark\":\"◎\",\"horse_number\":\"3\",\"horse_name\":\"サンプルホース\",\"comment\":\"末脚の安定感を評価\",\"confidence_code\":\"high\",\"confidence_percent\":82,\"scores\":{\"total\":82,\"index\":75,\"bloodline\":68,\"pace\":88,\"training\":70}},{\"sort\":2,\"type\":\"taikou\",\"label\":\"対抗\",\"mark\":\"○\",\"horse_number\":\"7\",\"horse_name\":\"サブホース\",\"comment\":\"距離適性を重視\",\"confidence_code\":\"mid\",\"confidence_percent\":76,\"scores\":{\"total\":76,\"index\":72,\"bloodline\":74,\"pace\":70,\"training\":69}}]",
    "_aikl_race_results_json": "[]",
    "_aikl_race_bets_json": "[{\"sort\":1,\"type\":\"win\",\"type_label\":\"単勝\",\"ticket\":\"3\",\"stake\":1000,\"result\":\"pending\",\"result_label\":\"\",\"payout\":0,\"comment\":\"本命を信頼\"}]"
  }
}
```

## 11. curlサンプル

```bash
curl -X POST "https://example.com/wp-json/wp/v2/race_prediction" \
  -u "api-user:application-password" \
  -H "Content-Type: application/json" \
  -d @race_prediction_payload.json
```

## 11.1 Codex実装時の推奨フロー

Codexには以下の順で動かせるようにしてください。

1. ライターIDを決定する
2. レースの一意キーを決める
   - 推奨: `race_date + race_venue + race_number + linked_character_id`
3. 既存投稿検索を行う
4. あれば更新、なければ新規作成
5. RESTレスポンスの `id` を保存する
6. 結果確定後は同じ `id` に対して更新する

## 11.2 既存投稿判定の推奨方法

WordPress RESTだけで完全一致検索しづらい場合は、以下のいずれかを採用してください。

- 方法A:
  - 既存投稿一覧を取得してアプリ側でmeta比較する
- 方法B:
  - 別途 `external_key` 用metaを追加して一意管理する

現状のテーマには `external_key` は未実装です。
Codex運用を安定させるなら、将来的には以下の追加を推奨します。

- `_aikl_external_race_key`

推奨値:

```text
2026-07-24|札幌|11R|11
```

ここで最後の `11` は `linked_character_id` です。

## 12. 更新サンプル

結果確定後は同一投稿を更新します。

更新対象の代表例:

- `_aikl_race_status`
- `_aikl_race_status_label`
- `_aikl_race_notice`
- `_aikl_race_results_json`
- `_aikl_race_bets_json`
- `_aikl_race_review`
- `_aikl_race_conclusion`

## 12.1 Codexへの更新ルール

更新時は、既存値を壊さないために次を守ってください。

- レース前更新:
  - picks を更新
  - results は空配列のまま
- レース後更新:
  - results を投入
  - bets を結果版に更新
  - status を `finalized`
- 記事本文を更新する場合:
  - タイトルは原則維持
  - excerpt は必要に応じて差し替え可

## 13. 旧形式との互換

現行テーマは以下の旧形式をまだ読めます。

- `_aikl_race_picks`
- `_aikl_race_results`
- `_aikl_race_bets`
- `_aikl_race_weather_track`
- `_aikl_race_confidence`

ただし、**新規REST投稿では旧形式を使わないこと** を原則とします。

## 14. 今後の改善候補

将来的には以下が可能です。

- JSON metaを string ではなく object/array として扱う専用RESTフィールド化
- 管理画面のリピーターUI化
- character 名や会場名のコード管理
- 入力バリデーションのサーバー側強化

## 15. Codex向け最終要約

別プロジェクトのCodexに伝えるべき最重要点は以下です。

- `race_prediction` を REST で作成・更新する
- 新形式metaのみ使う
- `picks/results/bets` は **JSON文字列**
- レース前とレース後で同じ投稿を更新する
- `race_status` は機械用、`race_status_label` は表示用
- 失敗時は payload とレスポンスを必ず記録する
