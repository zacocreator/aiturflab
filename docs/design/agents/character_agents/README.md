# Character Agent Design Index

このディレクトリは、予想キャラクターAgentの設計書を管理する。

## 基本方針

Score Agent は専門スコアを出す層であり、正式な予想主体ではない。

正式な予想印は Character Agent が出す。記事生成・WordPress投稿・正式Validationでは、原則として Character Agent 以降の `agent_predictions.mark` を使う。

## Character Agent一覧

| Agent | 役割 | 設計書 |
|---|---|---|
| `index_character_agent_v0` | 指数重視の予想キャラ | `index_character_agent_v0.md` |
| `pace_character_agent_v0` | 展開重視の予想キャラ | `pace_character_agent_v0.md` |
| `condition_character_agent_v0` | 条件適性重視の予想キャラ | `condition_character_agent_v0.md` |
| `pedigree_character_agent_v0` | 血統重視の予想キャラ | `pedigree_character_agent_v0.md` |
| `workout_character_agent_v0` | 調教重視の予想キャラ | `workout_character_agent_v0.md` |
| `supervisor_character_agent_v0` | 各キャラ予想を統括するキャラ | `supervisor_character_agent_v0.md` |

## 記事の種類

- Character記事: 各キャラの視点で作る予想記事。
- Supervisor記事: 複数キャラの予想を見たうえで作る統括予想記事。

Article Layer は `prediction_run_id + race_id + agent_id` を入力にして、どのキャラクターの記事でも生成できるようにする。

## 実装優先順

1. `index_character_agent_v0` を正式な記事入力にする
2. `pace_character_agent_v0`
3. `condition_character_agent_v0`
4. `pedigree_character_agent_v0`
5. `workout_character_agent_v0`
6. `supervisor_character_agent_v0`

実装時は、各Character Agentを一括で完全化するより、共通基盤を使い回しながら順に保存・preview・Validationまで通す。
