# Pace Agent v0 Design

## 1. Purpose

`Pace Agent v0` は、レース当日より前に利用可能な過去走情報と Core DB のペース要約を使い、各馬のペース適性と簡易な展開利不利を補助評価する Agent である。

この Agent は以下を目的とする。

- `runner_feature_pace` を生成する
- `pace_agent_v0` を `agent_scores` に保存する
- `index / workout / condition / pedigree` と並ぶ補助 Agent として比較可能にする
- まだ `strength_score` や統括 Prediction には混ぜない

## 2. Current Position

現時点で既存の主要 Agent / Feature は以下である。

- `result_time_index_scores`
- `runner_feature_time_index`
- `runner_feature_workout`
- `runner_feature_condition`
- `runner_feature_pedigree`
- `index_agent_v0`
- `workout_agent_v0.1.1`
- `condition_agent_v0`
- `pedigree_agent_v0.1.1`

`Pace Agent v0` は、この次に追加する補助 Agent として位置づける。

## 3. Scope

### 3.1 In Scope

- `runner_feature_pace` schema / generator / preview
- `pace_agent_v0` preview / save
- `agent_scores` への保存
- `jra-only` を主軸にした summary / validation
- year 別 coverage / unknown_rate の観察

### 3.2 Out Of Scope

- 本格的な隊列シミュレーション
- 枠順、同型先行馬、発走時刻を使った精密な展開予測
- Article 連携
- 統括 Prediction
- `strength_score` への統合
- ROI 最適化

## 4. Design Principle

- Feature / Agent / Validation の責務を分ける
- future leakage を避ける
- v0 では「想定ペースの完全予測」ではなく、「過去走から見たペース適性の補助評価」に留める
- unknown は低評価ではなく評価不能として扱う
- confidence はデータの厚さであり、予想力そのものではない

## 5. Data Sources

v0 で使うテーブルは以下とする。

- `races`
- `results`
- `race_pace_metrics`
- `race_laps`
- `entries`

必要に応じて `runner_feature_time_index` を参照候補にできるが、v0 ではまず Pace 独立評価を優先し、必須依存にはしない。

## 6. Future Leakage Rule

- 対象レース日より前のレースのみ使う
- 同一 `race_id` の結果は使わない
- MVP では `past_race_date < target_race_date`
- 同日内制御は後続課題とする

## 7. Core Interpretation

v0 では `race_pace_metrics` の以下を基礎事実として扱う。

- `first3f`
- `last3f`
- `first4f`
- `last4f`

ここから簡易なペース差分を作る。

- `pace_delta_3f = first3f - last3f`
- `pace_delta_4f = first4f - last4f` が取れる場合は補助

解釈は以下とする。

- `pace_delta` が大きく正: 前半が速く、差し有利寄り
- `pace_delta` が大きく負: 前半が遅く、前残り寄り
- `pace_delta` が 0 付近: 平均的

## 8. v0 Feature Strategy

v0 は「各馬の過去走が、どのペース環境で相対的に走れていたか」を簡易に集約する。

### 8.1 Initial Feature Columns

`runner_feature_pace` にまず保存する候補:

- `race_id`
- `horse_id`
- `recent_pace_delta`
- `recent_pace_delta_3r_mean`
- `recent_pace_delta_5r_mean`
- `pace_fit_fast_score`
- `pace_fit_slow_score`
- `preferred_pace_type`
- `expected_pace_type`
- `pace_match_score`
- `running_style_proxy`
- `front_pressure`
- `style_advantage_score`
- `pace_feature_confidence`
- `feature_version`
- `feature_run_id`
- `computed_at`

### 8.2 Meaning

- `recent_pace_delta`: 直近1走の pace_delta
- `recent_pace_delta_3r_mean`: 近3走平均
- `recent_pace_delta_5r_mean`: 近5走平均
- `pace_fit_fast_score`: ハイ寄りペースでの適性
- `pace_fit_slow_score`: スロー寄りペースでの適性
- `preferred_pace_type`: その馬が比較的走りやすい傾向
- `expected_pace_type`: 対象レースの想定ペース
- `pace_match_score`: `preferred` と `expected` の一致度
- `running_style_proxy`: 過去走通過順から見た簡易脚質
- `front_pressure`: レース全体の先行圧力
- `style_advantage_score`: 想定ペースに対する脚質利
- `pace_feature_confidence`: 材料の厚さ

## 9. Simplified Running Style Proxy

v0 では通過順文字列 `corner_order` から簡易脚質を推定する。

候補:

- `front`
- `stalker`
- `midpack`
- `closer`
- `unknown`

簡易ルール例:

- 4角または終盤通過順が 1-3 番手中心: `front`
- 4-6 番手中心: `stalker`
- 7-10 番手中心: `midpack`
- 11 番手以降中心: `closer`

これは厳密脚質ではなく v0 の近似値として扱う。

## 10. Expected Pace Type

v0 では対象レースの想定ペースを、出走馬の `running_style_proxy` 集計から簡易推定する。

初期ルール:

- `front` が多い: `fast`
- `front + stalker` が薄い: `slow`
- それ以外: `average`

例:

- `front_count >= 3`: `fast`
- `front_count <= 1 and stalker_count <= 2`: `slow`
- その他: `average`

## 11. Pace Fit Score

各馬の過去走を `fast / average / slow` の大まかなペース帯に分ける。

初期ルール例:

- `pace_delta >= +1.0`: `fast`
- `pace_delta <= -1.0`: `slow`
- それ以外: `average`

そのうえで、各帯の平均 `outcome_score` を集約する。

`outcome_score` は既存 Agent と整合させる。

- 1着: `100`
- 2-3着: `80`
- 4-5着: `60`
- 6-9着: `40`
- 10着以下: `20`
- 欠損: `50`

## 12. Pace Match Logic

`expected_pace_type` と `preferred_pace_type` の関係で `pace_match_score` を作る。

初期方針:

- 一致: `70-80`
- 中立: `50`
- 不一致: `20-40`

v0 は coarse な評価に留める。

## 13. Confidence Rule

confidence は以下を中心に決める。

- 過去走件数
- `pace_delta` を算出できる走数
- `running_style_proxy` を推定できる走数

初期案:

- `0.9`: pace 有効走 `>= 8` and style 有効走 `>= 5`
- `0.8`: pace 有効走 `>= 6`
- `0.7`: pace 有効走 `>= 4`
- `0.5`: pace 有効走 `>= 2`
- `0.3`: pace 有効走 `>= 1`
- `0.0`: それ以外

## 14. Unknown Handling

unknown は評価不能とする。

- `raw_score = NULL`
- `normalized_score = NULL`
- `rank = NULL`
- `confidence = 0.0`

## 15. Pace Agent Score

`pace_agent_v0` は以下を主成分とする。

- `pace_match_score`
- `style_advantage_score`
- `pace_fit_fast_score`
- `pace_fit_slow_score`
- `pace_feature_confidence`

初期方針:

- `pace_match_score` を主軸
- `style_advantage_score` を補助
- confidence で軽く重み付け
- スコアは 0-100 に収める

## 16. DDL Sketch

`runner_feature_pace` の初期 DDL イメージ:

```sql
CREATE TABLE IF NOT EXISTS runner_feature_pace (
  race_id TEXT NOT NULL,
  horse_id TEXT NOT NULL,
  recent_pace_delta REAL NULL,
  recent_pace_delta_3r_mean REAL NULL,
  recent_pace_delta_5r_mean REAL NULL,
  pace_fit_fast_score REAL NULL,
  pace_fit_slow_score REAL NULL,
  preferred_pace_type TEXT NULL,
  expected_pace_type TEXT NULL,
  pace_match_score REAL NULL,
  running_style_proxy TEXT NULL,
  front_pressure REAL NULL,
  style_advantage_score REAL NULL,
  pace_feature_confidence REAL NOT NULL,
  feature_version TEXT NOT NULL,
  feature_run_id TEXT NULL,
  computed_at TEXT NOT NULL,
  PRIMARY KEY (race_id, horse_id, feature_version)
);
```

## 17. Save Strategy

保存先は既存設計に合わせて `agent_scores` を使う。

- `agent_id = pace_agent_v0`
- `prediction_version = pace_score_v0.1.0`

まだ `agent_predictions` へは保存しない。

## 18. Validation View

最初に見る項目:

- race_count
- horse_count
- scored_count
- unknown_count / unknown_rate
- raw_score min / max / avg
- normalized_score min / max / avg
- confidence distribution
- `pace_rank_1` 勝率 / 複勝率
- `pace_rank_top3` 勝率 / 複勝率
- year 別 coverage / unknown_rate
- `jra-only` と all の差

## 19. Recommended Implementation Order

1. `docs/design/pace_agent_v0_design.md`
2. `src/features/pace/schema.py`
3. `src/features/pace/repository.py`
4. `src/features/pace/generator.py`
5. `scripts/generate_runner_feature_pace.py`
6. `scripts/preview_runner_feature_pace.py`
7. `src/agents/prediction/pace_agent_v0.py`
8. `scripts/run_pace_agent_v0.py`
9. `scripts/summarize_pace_agent_v0.py`
10. 2024-01 小範囲確認
11. 2024通年
12. 全期間

## 20. Completion Criteria

以下を満たせば `Pace Agent v0` の MVP 基盤が成立したとみなす。

- `runner_feature_pace` が race / horse 単位で保存できる
- future leakage を避けられている
- `pace_agent_v0` が `agent_scores` に保存できる
- `jra-only` 主軸で summary / validation できる
- `index / workout / condition / pedigree` と並列比較できる

## 21. Immediate Next Task

次はこの設計に沿って、まず `runner_feature_pace` schema / repository / generator の実装に進む。

## 22. Adopted MVP Baseline (2026-07-10)

Pace Agent v0 の MVP 基準は以下で固定する。

- `feature_version`: `feature_v0.5.2`
- `prediction_version`: `pace_score_v0.1.2`
- `feature_run_id`: `pace_feature_20160101_20260708_20260710_v052`
- `prediction_run_id`: `pace_score_v0_1_2_20160101_20260708_20260710`

採用した主な変更点:

- `surface x distance_band` ごとに `expected_pace_type` の `fast / slow` 閾値を分岐
- `turf_short`
- `turf_middle_long`
- `dirt_short`
- `dirt_middle_long`
- `confidence` は `v0.1.1` の厳しめ配分を維持

この版では、Pace Agent の骨格は維持しつつ、`fast` 偏重を緩和し、`average` を中間帯として戻した。

## 23. Full-Range Confirmation (2016-01-01 to 2026-07-08)

### all

- `race_count`: `57,706`
- `horse_count`: `721,124`
- `scored_count`: `630,775`
- `unknown_count`: `90,349`
- `unknown_rate`: `12.53%`
- `raw_score min / max / avg`: `24.352 / 82.609 / 50.7509`
- `normalized_score avg`: `43.9796`

`expected_pace_type` distribution:

- `fast`: `360,398`
- `average`: `269,940`
- `slow`: `90,786`

### jra-only

- `race_count`: `36,521`
- `horse_count`: `509,377`
- `scored_count`: `453,391`
- `unknown_count`: `55,986`
- `unknown_rate`: `10.99%`
- `raw_score min / max / avg`: `24.352 / 82.609 / 51.2309`
- `normalized_score avg`: `44.8728`

`expected_pace_type` distribution:

- `fast`: `306,664`
- `average`: `146,141`
- `slow`: `56,572`

Validation snapshot:

- `pace_rank_1`: win `7.66%`, place `23.29%`, win ROI `0.7380`, place ROI `0.7377`
- `pace_rank_top3`: win `7.37%`, place `22.44%`, win ROI `0.7043`, place ROI `0.7230`

## 24. Interpretation of v0.1.2

- `fast` は依然として最多だが、`v0.1.1` より明確に緩和された
- `average` は中間帯として機能する件数まで戻った
- `slow` は少ないが消えておらず、低前圧群として残っている
- `confidence` はデータ材料の厚さであり、予想力そのものではない
- `unknown` は低評価ではなく評価不能として扱う
- `strength_score` にはまだ混ぜない

JRA の race 単位集計では以下の傾向が確認できた。

- `slow`: avg `front_pressure = 0.499`, avg `actual_pace_delta = 0.089`
- `average`: avg `front_pressure = 4.703`, avg `actual_pace_delta = -1.213`
- `fast`: avg `front_pressure = 8.865`, avg `actual_pace_delta = -1.789`

これは、少なくとも `slow / average / fast` の並びとしては妥当な分離になっていることを示す。

## 25. Remaining Limitations

- `fast` はまだ最多であり、将来さらに微調整の余地がある
- `expected_pace_type` はまだ簡易推定であり、クラス差は吸収していない
- `corner_order` ベースの脚質 proxy は coarse である
- 地方・対象外を含むと `unknown` は増えるため、評価主軸は `jra-only` とする
- 本格的な pace simulation、ラップ形状分類、クラス別 pace モデルは Future Work

## 26. MVP Completion Memo

Pace Agent v0 は、現時点では補助 Agent として MVP 完了扱いとする。

完了条件として満たしたもの:

- `runner_feature_pace` の schema / repository / generator 実装
- future leakage 回避
- `pace_agent_v0` の preview / save / summary 実装
- `agent_scores` への保存
- `jra-only` と `all` の両方で全期間 summary 確認
- `surface x distance_band` 閾値調整による `fast` 偏重の緩和

今後は、統括 Prediction に混ぜる前提ではなく、まず他 Agent と同列の補助評価軸として比較観察する。
## 27. Specialist Article Compatibility (2026-07-12)

`pace_agent_v0` is now the first non-index specialist agent connected to the article input path.

Implemented behavior:

- Saves both `agent_scores` and `agent_predictions` for `agent_id = pace_agent_v0`.
- Uses `agent_predictions.mark` for standalone pace specialist marks.
- Stores article-compatible generic metadata:
  - `strength_score` = pace raw score
  - `strength_rank` = pace rank
  - `normalized_score`
  - `feature_confidence`
- Stores pace-specific metadata in `metadata_json`:
  - `pace_score`
  - `pace_rank`
  - `expected_pace_type`
  - `preferred_pace_type`
  - `pace_match_score`
  - `running_style_proxy`
  - `front_pressure`
  - `style_advantage_score`
  - `valid_pace_run_count`
  - `valid_style_run_count`
  - `pace_feature_confidence`
- Article preview can be generated with `--agent-id pace_agent_v0`.

Initial mark rule:

- `◎`: rank 1 with confidence >= 0.6
- `○`: rank 2
- `▲`: rank 3
- `△`: rank 4-5
- `☆`: rank <= 8, confidence >= 0.6, strong pace match and style advantage

Interpretation:

- This is a specialist pace opinion, not the integrated final prediction.
- `value_score` remains `NULL`; pace article wording should not treat `▲` as a value pick.
- `strength_score` is used as an article-compatible generic field and means pace score in this context.
- The supervisor / integrated prediction remains future work.
