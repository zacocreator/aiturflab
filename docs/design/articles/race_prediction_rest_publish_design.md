# Race Prediction REST 投稿設計

## 目的

この設計書は、競馬メディア基盤で生成した予想記事を WordPress の `race_prediction` カスタム投稿タイプへ REST API 経由で投稿・更新するための、Codex 側の変換方針を定義する。

WordPress 側の正式な REST 仕様は以下を参照する。

- `docs/reference/rest-race-prediction-spec.md`

このファイルは WordPress / theme 側との外部連携仕様なので、配置先は `docs/reference` で問題ない。Codex 側の実装設計は `docs/design`、手動運用手順は `docs/operations` に分けて管理する。

## 対象投稿タイプ

新しい投稿先は以下とする。

```text
post_type: race_prediction
create:    POST /wp-json/wp/v2/race_prediction
update:    POST /wp-json/wp/v2/race_prediction/{post_id}
```

旧 `keiba_prediction` 投稿タイプと旧 meta は互換・検証用として扱う。今後の新規投稿は `race_prediction` と `_aikl_*` meta を使う。

## 責務分離

Article 層と CMS 投稿層は分離する。

- Article 層は、予想データから構造化記事 JSON と Markdown 本文を生成する。
- CMS 投稿層は、構造化記事 JSON と Markdown 本文を WordPress REST payload に変換する。
- WordPress / theme 層は、`_aikl_*` meta を使って表示する。

CMS 投稿層は予想事実を作らない。記事生成済みデータを REST 仕様へ写像するだけにする。

## 入力データ

主な入力は `scripts/build_structured_article_preview.py` または Ollama 生成済みの structured article JSON と Markdown とする。

必要な最小入力:

- `race_id`
- `race_date`
- `racecourse`
- `race_number`
- `race_name`
- `surface`
- `distance`
- `track_condition`
- `field_size`
- `race_highlight`
- `summary`
- `confidence`
- `marks`
- `bets`
- `metadata.agent_id` または `metadata.character_key`

## WordPress REST Payload

REST payload の基本形は以下。

```json
{
  "title": "",
  "status": "draft",
  "excerpt": "",
  "content": "",
  "slug": "",
  "meta": {}
}
```

`status` は WordPress の投稿ステータスで、MVP では `draft` を基本とする。

`_aikl_race_status` はレース記事の業務ステータスであり、WordPress の `status` とは別物として扱う。

## レースステータス

予想公開済み、結果未確定:

```text
WordPress status: draft または publish
_aikl_race_status: published
_aikl_race_status_label: 予想公開中
_aikl_race_results_json: []
```

予想作成前の枠だけ作る場合:

```text
_aikl_race_status: scheduled
_aikl_race_status_label: 準備中
```

JRA-VAN 公式結果反映後:

```text
_aikl_race_status: finalized
_aikl_race_status_label: 結果確定
```

速報結果は quick validation / quick review 用であり、公式確定扱いにはしない。`finalized` は Core DB の `results / payouts` が正式更新された後に使う。

## Meta Mapping

### 基本 meta

| WordPress meta key | Source | 備考 |
|---|---|---|
| `_aikl_linked_character_id` | config の agent / character mapping | 必須。WordPress 側 character 投稿 ID |
| `_aikl_race_date` | `race_date` | `YYYY-MM-DD` |
| `_aikl_race_grade` | `grade` / `grade_badge` | 未取得なら空文字 |
| `_aikl_race_venue` | `racecourse` | 例: `福島` |
| `_aikl_race_number` | `race_number` | `11R` 形式 |
| `_aikl_race_surface` | `surface` | `芝` / `ダート` / `障害` |
| `_aikl_race_distance` | `distance` | `1800m` 形式 |
| `_aikl_race_post_time` | `start_time` | `HH:MM`。未取得なら空文字 |
| `_aikl_race_weather` | 未取得 | MVP では空文字 |
| `_aikl_race_track_condition` | `track_condition` | 未取得なら空文字 |
| `_aikl_race_runner_count` | `field_size` | 整数 |
| `_aikl_race_pace` | pace summary | 任意 |
| `_aikl_race_status` | publish workflow | `scheduled` / `published` / `finalized` |
| `_aikl_race_status_label` | publish workflow | 表示用 |
| `_aikl_race_update_time` | publish time | `YYYY-MM-DD HH:MM` |
| `_aikl_race_notice` | generated notice | オッズ時点などの注意書き |
| `_aikl_race_confidence_summary` | `confidence.reason` | 自信度理由 |
| `_aikl_race_confidence_score` | `confidence.score` | 0-100 |
| `_aikl_race_commentary` | `race_highlight` | 見どころ |
| `_aikl_race_review` | review text | レース前は空文字 |
| `_aikl_race_conclusion` | `summary` | 予想結論 |

### JSON meta

以下は REST payload 上では配列・オブジェクトではなく、JSON 文字列として送る。

| WordPress meta key | Source |
|---|---|
| `_aikl_race_picks_json` | `marks` |
| `_aikl_race_results_json` | official result rows。レース前は `[]` |
| `_aikl_race_bets_json` | `bets` |

正しい形式:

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

## Picks Mapping

内部の `marks` は `_aikl_race_picks_json` へ変換する。

| Internal mark | type | label |
|---|---|---|
| `◎` | `honmei` | `本命` |
| `○` | `taikou` | `対抗` |
| `▲` | `tannan` | `単穴` |
| `△` | `renka` | `連下` |
| `☆` | `ana` | `穴` |

各 pick の基本形:

```json
{
  "sort": 1,
  "type": "honmei",
  "label": "本命",
  "mark": "◎",
  "horse_number": "3",
  "horse_name": "サンプルホース",
  "comment": "指数面を中心に評価。",
  "confidence_code": "high",
  "confidence_percent": 82,
  "scores": {
    "total": 82,
    "index": 75,
    "pace": 68,
    "axis": 88,
    "value": 70
  }
}
```

不明な score は推測せず `null` にする。

## Bets Mapping

内部の `bets` は `_aikl_race_bets_json` へ変換する。

| Internal bet type | REST type | REST label |
|---|---|---|
| `単勝` | `win` | `単勝` |
| `複勝` | `place` | `複勝` |
| `馬連` | `quinella` | `馬連` |
| `馬単` | `exacta` | `馬単` |
| `ワイド` | `wide` | `ワイド` |
| `三連複` | `trio` | `三連複` |
| `三連単` | `trifecta` | `三連単` |

レース前:

```json
{
  "sort": 1,
  "type": "wide",
  "type_label": "ワイド",
  "ticket": "3-7",
  "stake": 1000,
  "result": "pending",
  "result_label": "",
  "payout": 0,
  "comment": "本命と対抗の安定寄り。"
}
```

結果反映後:

- `result`: `hit` または `miss`
- `result_label`: `的中` または `不的中`
- `payout`: 払戻金額

## Results Mapping

レース前、または公式結果未反映:

```json
[]
```

公式結果反映後:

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

## 既存投稿の特定

現時点の推奨キー:

```text
race_date + race_venue + race_number + linked_character_id
```

ただし WordPress REST だけで meta 完全一致検索が扱いにくい場合は、MVP では slug を使う。

```text
<race_id>-<agent_id>
```

将来 WordPress 側に `_aikl_external_race_key` が追加されたら、以下に寄せる。

```text
YYYY-MM-DD|venue|race_number|linked_character_id
```

## 必要な設定

`config/local.wordpress.json` に、投稿タイプとキャラクター投稿 ID の対応を持たせる。

例:

```json
{
  "WordPress": {
    "BaseUrl": "https://example.com",
    "Username": "wordpress-user",
    "ApplicationPassword": "xxxx xxxx xxxx xxxx xxxx xxxx",
    "DefaultStatus": "draft",
    "RestApiBasePath": "/wp-json/wp/v2",
    "PostType": "race_prediction",
    "CharacterIds": {
      "index_llm_character_agent_v0": 11,
      "index_character_agent_v0": 11,
      "pace_character_agent_v0": 12,
      "pedigree_character_agent_v0": 13,
      "workout_character_agent_v0": 14,
      "condition_character_agent_v0": 15,
      "supervisor_character_agent_v0": 16
    }
  }
}
```

`_aikl_linked_character_id` が解決できない場合は、REST 送信前に失敗させる。未設定のまま投稿して WordPress 側の表示崩れを起こさない。

## 実装状態

旧スクリプト:

```text
scripts/publish_structured_article_to_wordpress.py
```

現状:

- default post type が `keiba_prediction`
- meta が `race_id`, `marks_json`, `bets_json`, `structured_payload_json` など旧形式
- `_aikl_*` meta を生成していない
- `_aikl_linked_character_id` を必須チェックしていない

新仕様用の実装:

```text
src/cms/race_prediction_payload.py
scripts/publish_race_prediction_to_wordpress.py
```

実装済み:

1. `race_prediction` 用 payload builder。
2. structured article JSON から `_aikl_*` meta への変換。
3. picks / results / bets の JSON 文字列化。
4. `CharacterIds` または `--linked-character-id` による `_aikl_linked_character_id` 解決。
5. `race_prediction` への下書き投稿。
6. 同一 slug の既存下書き更新。
7. 実投稿前の WordPress REST schema check。

未完了:

1. WordPress 側 `race_prediction` endpoint に `meta` property が公開されていない。
2. そのため `_aikl_*` meta 保存はまだ確認できない。
3. WordPress 側で `_aikl_*` meta を `register_post_meta(... show_in_rest => true ...)` する必要がある。

Codex 側の新CLIは、`meta` が REST schema にない場合は通常投稿を停止する。本文投稿だけをデバッグする場合は `--skip-schema-check` を使えるが、meta 保存は保証しない。

## MVP 完了条件

- structured article JSON から `race_prediction` REST payload を生成できる。
- `_aikl_race_picks_json`, `_aikl_race_results_json`, `_aikl_race_bets_json` が JSON 文字列として送信される。
- `_aikl_linked_character_id` が必ず入る。
- レース前投稿は `_aikl_race_status=published`、結果 JSON は `[]` になる。
- 同じ race / character の投稿を新規作成ではなく更新できる。
- 投稿時に request payload、WordPress response `id/link/status`、エラー本文をログへ残せる。
