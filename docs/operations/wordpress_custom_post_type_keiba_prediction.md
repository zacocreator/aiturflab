# WordPress カスタム投稿タイプ設計指示書

## 目的

競馬メディア基盤から生成した予想記事を、通常の投稿とは分けて WordPress に保存・表示できるようにする。

対象は以下の中間形式で生成される予想記事。

- 構造化JSON
- 記事プレビュー用Markdown
- 将来的な Ollama 生成本文

## 作成したい投稿タイプ

### 投稿タイプ名

```text
keiba_prediction
```

### 表示名

```text
競馬予想記事
```

### 用途

1レースごとの予想記事を保存する。

通常のブログ投稿とは分け、後から以下で検索・一覧化できるようにする。

- 開催日
- 競馬場
- レース番号
- レース名
- race_id
- agent_id
- prediction_run_id
- 自信度
- 投稿状態

## URL構造

希望URL:

```text
/keiba-prediction/{race_id}/
```

例:

```text
https://zaco-creator.club/keiba-prediction/2026070503020411/
```

WordPress側の rewrite slug:

```text
keiba-prediction
```

## 投稿タイトル

Codex側から以下のようなタイトルを渡す。

```text
2026-07-05 福島11R ジュライステークス 予想
```

WordPress側で自動生成してもよいが、基本はAPI payloadの `title` を採用する。

## 本文

本文は Markdown から HTML 変換したものを `post_content` に入れる。

MVPでは、以下の章立てを想定する。

1. レース基本情報
2. このレースの見どころ
3. 最終予想印
4. 予想の結論
5. 印を付けた馬の根拠
6. 買い目
7. 自信度

## カスタムフィールド

Advanced Custom Fields などを使う場合、以下のフィールドを作成する。

フィールド名は REST API 連携しやすいように英数字・snake_case にする。

### レース情報

| field name | type | example |
|---|---|---|
| race_id | text | 2026070503020411 |
| race_date | date/text | 2026-07-05 |
| racecourse | text | 福島 |
| race_number | number | 11 |
| race_name | text | ジュライステークス |
| start_time | text | 15:30 |
| surface | text | ダート |
| distance | number | 1700 |
| track_condition | text | 不明 |
| field_size | number | 15 |

### 予想run情報

| field name | type | example |
|---|---|---|
| prediction_run_id | text | supervisor_v0_1_1_20260101_20260708_20260713 |
| agent_id | text | supervisor_agent_v0 |
| article_version | text | structured_article_v0.1.0 |
| generated_at | datetime/text | 2026-07-16Txx:xx:xx |

### 自信度

| field name | type | example |
|---|---|---|
| confidence_score | number | 65 |
| confidence_grade | text | 有力 |
| confidence_reason | textarea | 本命候補のconfidenceと印全体の平均confidenceをもとに判定しました。 |

### 買い目

MVPでは本文に表示できればよい。

構造化して保存する場合は、繰り返しフィールドまたはJSONフィールドにする。

推奨:

```text
bets_json
```

type:

```text
textarea / json
```

例:

```json
[
  {
    "bet_type": "単勝",
    "selections": [
      {
        "horse_number": 1,
        "horse_name": "メリークリスマス"
      }
    ],
    "amount": 1200,
    "reason": "本命馬を単勝で押さえる買い目。"
  }
]
```

### 印

構造化して保存する場合は、以下をJSONとして保存する。

```text
marks_json
```

例:

```json
[
  {
    "mark": "◎",
    "horse_number": 1,
    "horse_name": "メリークリスマス",
    "reason": "総合評価は1位、スコア99.4で上位に入っています。"
  }
]
```

### 元データ全体

後から再表示・検証できるよう、生成時の構造化JSON全体を保存する。

```text
structured_payload_json
```

type:

```text
textarea / json
```

これは必須に近い。

WordPress表示を変更したくなった場合でも、元データから再レンダリングできる。

## タクソノミー

必要なら以下を追加する。

### 競馬場

taxonomy:

```text
keiba_racecourse
```

terms:

```text
札幌 / 函館 / 福島 / 新潟 / 東京 / 中山 / 中京 / 京都 / 阪神 / 小倉
```

### 記事種別

taxonomy:

```text
keiba_article_type
```

terms:

```text
予想 / 速報振り返り / 公式結果回顧
```

MVPでは必須ではない。

まずはカスタムフィールドだけでもよい。

## REST API で投稿できる状態

Codex側から WordPress REST API で投稿するため、以下を満たす。

### REST API endpoint

```text
POST /wp-json/wp/v2/keiba_prediction
```

または、環境によっては:

```text
POST /index.php?rest_route=/wp/v2/keiba_prediction
```

### 必要な権限

Application Password を使うユーザーに、以下の権限が必要。

- `keiba_prediction` の作成
- `keiba_prediction` の編集
- `draft` 投稿の作成
- 必要なら `publish` 投稿

MVPでは `draft` 投稿まででよい。

## REST API payload 例

```json
{
  "title": "2026-07-05 福島11R ジュライステークス 予想",
  "status": "draft",
  "slug": "2026070503020411",
  "content": "<h1>2026-07-05 福島11R ジュライステークス 予想</h1>...",
  "meta": {
    "race_id": "2026070503020411",
    "race_date": "2026-07-05",
    "racecourse": "福島",
    "race_number": 11,
    "race_name": "ジュライステークス",
    "start_time": "15:30",
    "surface": "ダート",
    "distance": 1700,
    "track_condition": "不明",
    "field_size": 15,
    "prediction_run_id": "supervisor_v0_1_1_20260101_20260708_20260713",
    "agent_id": "supervisor_agent_v0",
    "article_version": "structured_article_v0.1.0",
    "confidence_score": 65,
    "confidence_grade": "有力",
    "confidence_reason": "本命候補のconfidenceと印全体の平均confidenceをもとに判定しました。",
    "marks_json": "...",
    "bets_json": "...",
    "structured_payload_json": "..."
  }
}
```

## PHP実装例

テーマの `functions.php` または専用プラグインに追加する。

MVPでは専用プラグイン化を推奨する。

```php
<?php

add_action('init', function () {
    register_post_type('keiba_prediction', [
        'labels' => [
            'name' => '競馬予想記事',
            'singular_name' => '競馬予想記事',
            'add_new_item' => '競馬予想記事を追加',
            'edit_item' => '競馬予想記事を編集',
        ],
        'public' => true,
        'show_ui' => true,
        'show_in_rest' => true,
        'has_archive' => true,
        'rewrite' => [
            'slug' => 'keiba-prediction',
            'with_front' => false,
        ],
        'supports' => [
            'title',
            'editor',
            'excerpt',
            'custom-fields',
            'thumbnail',
        ],
        'menu_position' => 5,
        'menu_icon' => 'dashicons-chart-line',
    ]);
});

add_action('init', function () {
    $fields = [
        'race_id' => 'string',
        'race_date' => 'string',
        'racecourse' => 'string',
        'race_number' => 'integer',
        'race_name' => 'string',
        'start_time' => 'string',
        'surface' => 'string',
        'distance' => 'integer',
        'track_condition' => 'string',
        'field_size' => 'integer',
        'prediction_run_id' => 'string',
        'agent_id' => 'string',
        'article_version' => 'string',
        'generated_at' => 'string',
        'confidence_score' => 'integer',
        'confidence_grade' => 'string',
        'confidence_reason' => 'string',
        'marks_json' => 'string',
        'bets_json' => 'string',
        'structured_payload_json' => 'string',
    ];

    foreach ($fields as $key => $type) {
        register_post_meta('keiba_prediction', $key, [
            'type' => $type,
            'single' => true,
            'show_in_rest' => true,
            'auth_callback' => function () {
                return current_user_can('edit_posts');
            },
        ]);
    }
});
```

## 重要な注意点

### Application Password

Application Password はWordPressログインパスワードではなく、REST API用の専用パスワードを使う。

### 下書き運用

MVPでは `status = draft` を推奨する。

自動公開は、本文・買い目・表記の確認が安定してからにする。

### 重複投稿

同じ `race_id` の投稿が複数できないように、Codex側またはWordPress側で既存投稿検索を行う。

MVPでは以下のどちらか。

- `slug = race_id` にして同じslugの投稿を更新する
- `meta race_id` で検索して既存投稿があれば更新する

### オッズ表記

買い目に使うオッズは直前オッズとは限らない。

本文または注意書きに以下を入れる。

```text
記載のオッズは取得時点の参考値であり、直前オッズとは異なる可能性があります。
```

## Codex側で次に対応すること

WordPress側のカスタム投稿タイプが作成されたら、Codex側は以下を追加する。

1. `publish_article_to_wordpress.py` を `keiba_prediction` endpoint に対応
2. `structured_payload_json` を `meta` に保存
3. `marks_json` / `bets_json` を `meta` に保存
4. 既存 `race_id` 投稿の検索・更新
5. draft投稿テスト

## MVP完了条件

- WordPress管理画面に「競馬予想記事」が表示される
- REST APIで `keiba_prediction` に下書き投稿できる
- `race_id` などのmetaが保存される
- 投稿本文に予想記事Markdown変換後のHTMLが入る
- 同じ `race_id` の投稿を追跡できる
# 注意: 旧WordPress投稿仕様

このドキュメントは旧 `keiba_prediction` 投稿タイプ向けの手順です。

2026-07-24以降の新しいWordPress投稿仕様では、`race_prediction` 投稿タイプと `_aikl_*` metaを正とします。
新規実装・新規投稿では以下を参照してください。

- `docs/reference/rest-race-prediction-spec.md`
- `docs/design/articles/race_prediction_rest_publish_design.md`
- `docs/operations/race_prediction_rest_publish.md`

旧仕様は過去の検証ログ確認・互換調査用として残します。
