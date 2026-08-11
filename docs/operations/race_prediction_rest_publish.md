# Race Prediction REST 投稿 手動運用手順

## 目的

生成済みの予想記事 JSON / Markdown を、WordPress の `race_prediction` カスタム投稿タイプへ REST API 経由で下書き投稿または更新する。

この手順は旧 `keiba_prediction` 投稿ではなく、新しい `race_prediction` 投稿仕様を前提にする。

参照:

- `docs/reference/rest-race-prediction-spec.md`
- `docs/design/articles/race_prediction_rest_publish_design.md`

## 前提

- WordPress 側に `race_prediction` カスタム投稿タイプが存在する。
- REST API で `race_prediction` の作成・更新ができる。
- WordPress Application Password が発行済み。
- Codex 側の `config/local.wordpress.json` に接続情報がある。
- 対象キャラクターの WordPress `character` 投稿 ID が分かっている。
- structured article JSON と Markdown が生成済み。

## 重要ルール

- 新規投稿では旧 `keiba_prediction` 用 meta を使わない。
- 新仕様では `_aikl_*` meta のみを送る。
- `_aikl_race_picks_json`, `_aikl_race_results_json`, `_aikl_race_bets_json` は JSON 文字列として送る。
- WordPress の `status` と `_aikl_race_status` は別扱いにする。
- MVP の WordPress 投稿ステータスは `draft` を基本にする。
- 予想公開状態の記事は `_aikl_race_status=published` にする。
- 公式結果反映前は `_aikl_race_results_json=[]` にする。

## 設定

`config/local.wordpress.json` に以下を設定する。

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

`ApplicationPassword` は Git 管理しない。

`CharacterIds` が未設定の agent は投稿前に失敗させる。`_aikl_linked_character_id` がない投稿は、WordPress 側の表示とキャラクター紐づけが不安定になる。

## 投稿前チェック

1. structured article JSON が存在する。
2. Markdown 本文が存在する。
3. `race_id`, `race_date`, `racecourse`, `race_number`, `race_name` が取れている。
4. `marks` に 1 件以上の印がある。
5. `bets` が空配列または有効な買い目配列として入っている。
6. `metadata.agent_id` または `metadata.character_key` から WordPress character ID を解決できる。
7. picks / results / bets の meta が JSON 文字列になる。
8. WordPress 投稿先が `race_prediction` になっている。

## レース前投稿 payload の基本形

```json
{
  "title": "2026-07-19 小倉 11R レース名 予想",
  "status": "draft",
  "slug": "2026071910020811-index_llm_character_agent_v0",
  "excerpt": "小倉 11R のAI予想です。",
  "content": "Markdown本文またはHTML本文",
  "meta": {
    "_aikl_linked_character_id": 11,
    "_aikl_race_date": "2026-07-19",
    "_aikl_race_venue": "小倉",
    "_aikl_race_number": "11R",
    "_aikl_race_surface": "芝",
    "_aikl_race_distance": "1800m",
    "_aikl_race_status": "published",
    "_aikl_race_status_label": "予想公開中",
    "_aikl_race_results_json": "[]"
  }
}
```

`content` は当面 Markdown でもよいが、WordPress 表示で崩れる場合は HTML 変換を挟む。

## 公式結果反映後の更新

JRA-VAN の正式結果が Core DB に入った後、同じ投稿を更新する。

更新対象:

- `_aikl_race_status=finalized`
- `_aikl_race_status_label=結果確定`
- `_aikl_race_results_json`
- `_aikl_race_bets_json`
- `_aikl_race_review`
- `_aikl_race_conclusion`
- `_aikl_race_notice`

速報結果だけで `finalized` にしない。速報は quick validation / quick review として扱う。

## 既存投稿の特定

MVP では slug を使って同一 race / character を特定する。

```text
<race_id>-<agent_id>
```

将来 WordPress 側に `_aikl_external_race_key` が追加された場合は、以下のキーへ移行する。

```text
YYYY-MM-DD|venue|race_number|linked_character_id
```

## 現在の実装状態

2026-07-24 時点では、既存投稿スクリプトは旧仕様寄り。

該当:

```text
scripts/publish_structured_article_to_wordpress.py
```

現状:

- default post type が `keiba_prediction`
- meta が `race_id`, `marks_json`, `bets_json`, `structured_payload_json` など旧形式
- `_aikl_*` meta を生成しない
- `_aikl_linked_character_id` を必須化していない

新仕様へ移行するには、既存スクリプトを直接壊すより、新規スクリプトを追加する方が安全。

## 次の実装タスク

1. `src/cms/race_prediction_payload.py` を追加する。
2. structured article JSON / Markdown を `race_prediction` REST payload へ変換する。
3. `scripts/publish_race_prediction_to_wordpress.py` を追加する。
4. `--dry-run` で payload の `_aikl_*` meta を確認する。
5. 1 レースを `status=draft` で投稿する。
6. 同一 slug の再実行で更新できることを確認する。
7. 問題なければ全レース投稿へ広げる。

## 投稿後チェック

- WordPress response の `id`, `link`, `status` がログに残っている。
- WordPress 管理画面で `race_prediction` 下書きとして見える。
- `_aikl_linked_character_id` が入っている。
- `_aikl_race_picks_json` が JSON 文字列として保存されている。
- `_aikl_race_results_json` がレース前は `[]` になっている。
- `_aikl_race_bets_json` が JSON 文字列として保存されている。
- 旧 `keiba_prediction` 側に誤投稿していない。

## 2026-07-24 実装・テスト結果

Codex 側に新仕様用の投稿処理を追加した。

追加:

- `src/cms/race_prediction_payload.py`
- `scripts/publish_race_prediction_to_wordpress.py`

確認済み:

- structured article JSON / Markdown から `race_prediction` REST payload を生成できる。
- `_aikl_race_picks_json`, `_aikl_race_results_json`, `_aikl_race_bets_json` は JSON 文字列として生成できる。
- `--linked-character-id` 指定により `_aikl_linked_character_id` を payload に入れられる。
- `race_prediction` へ下書き投稿できる。
- 同一 slug の再実行で既存下書きを更新できる。

テスト投稿:

```text
post_type: race_prediction
post_id: 86
status: draft
slug: 2026071902011201-index_llm_character_agent_v0
```

ただし、WordPress REST schema を確認したところ、現時点の `race_prediction` endpoint は `meta` property を公開していない。

確認結果:

```text
OPTIONS /race_prediction
schema properties: date, id, slug, status, title, content, excerpt, race_status, ...
meta property: none
```

この状態では、Codex が `_aikl_*` meta を送っても WordPress 側で保存されない、または REST GET で確認できない可能性が高い。実測では `context=edit` で取得しても `meta` は空だった。

そのため、新CLIは実投稿前に REST schema を確認し、`meta` が公開されていない場合は停止する。

```text
WordPress race_prediction REST schema is not compatible with the new payload:
- REST schema does not expose a top-level 'meta' property.
```

デバッグ目的で本文投稿だけ確認したい場合のみ `--skip-schema-check` を使える。ただし、この場合も `_aikl_*` meta 保存は保証しない。

WordPress 側で必要な修正:

- `race_prediction` に対して `_aikl_*` meta を `register_post_meta` で登録する。
- 各 meta に `show_in_rest => true` を設定する。
- JSON文字列 meta は `type => string` として登録する。
- `_aikl_linked_character_id` は `type => integer` として登録する。
- 修正後、`OPTIONS /wp-json/wp/v2/race_prediction` の schema に `meta` property が出ることを確認する。
