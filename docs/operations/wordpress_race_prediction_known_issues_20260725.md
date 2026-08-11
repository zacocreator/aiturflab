## WordPress race_prediction 既知課題メモ

更新日: 2026-07-25
対象: `race_prediction` 投稿の REST 連携

### 1. `_aikl_race_commentary` が正常更新されない

- 症状:
  - Python 側で生成した `race_highlight` は新しい文面になっている。
  - `post_content` と `excerpt` は新しい文面で更新される。
  - ただし `meta._aikl_race_commentary` だけは更新時に不正な値になる。
- 実測:
  - REST update payload では `_aikl_race_commentary` に正しい日本語文字列が入っている。
  - WordPress 保存後の `context=edit` 取得では `_aikl_race_commentary` が `????????...` になった。
- 影響:
  - テンプレート側が `post_content` ではなく `_aikl_race_commentary` を表示に使っている場合、見どころ表示が崩れる。
- 修正候補:
  - `register_post_meta` 周辺の `sanitize_callback`
  - 保存先 meta の文字コード処理
  - テンプレートが参照しているフィールドの確認
  - DB/プラグイン側での文字化け経路確認

### 2. Linked Writer の正ID確認が必要

- 症状:
  - 当初 `linked_character_id=11` を使っていたが、実際の `野原しすう` は `character ID = 8` だった。
- 実測:
  - `/wp/v2/character/8` は `野原しすう`
  - `/wp/v2/character/11` は 404
- 対応:
  - `config/local.wordpress.json` に `CharacterIds` を追加済み
  - `index_llm_character_agent_v0` / `index_character_agent_v0` / `index_character` は `8` を使う
- 影響:
  - 設定なしで手入力 ID を使うと、Linked Writer が誤ったキャラに紐付く

### 3. 表示テンプレートの参照元確認が必要

- 症状:
  - `post_content` は更新されているのに、サイト表示が期待どおり変わらない可能性がある。
- 確認ポイント:
  - single template / custom block / ACF 的な表示実装
  - `excerpt`
  - `_aikl_race_commentary`
  - `_aikl_race_conclusion`
  - 独自 shortcode / REST キャッシュ

### 4. `race_prediction` meta 更新の統合確認が必要

- 現状:
  - `_aikl_linked_character_id` は REST update で正常更新できる。
  - `_aikl_race_commentary` は異常。
  - 他の `_aikl_*` meta は概ね更新されているが、全件一括確認は未実施。
- 確認対象:
  - `_aikl_race_commentary`
  - `_aikl_race_conclusion`
  - `_aikl_race_confidence_summary`
  - `_aikl_race_picks_json`
  - `_aikl_race_bets_json`

### 5. 運用上の暫定方針

- 予想記事の本文確認は `post_content` を優先する。
- ライター紐付けは `CharacterIds` 経由で自動解決する。
- `見どころ` の表示不整合は WordPress 側修正まで既知課題として扱う。
