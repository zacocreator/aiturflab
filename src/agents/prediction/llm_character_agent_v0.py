from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from src.agents.prediction.schema import (
    AGENT_PREDICTIONS_DDL,
    AGENT_SCORES_DDL,
    PREDICTION_AGENTS_DDL,
    PREDICTION_INDEXES_DDL,
    PREDICTION_RUNS_DDL,
)
from src.common.sqlite_connection import sqlite_connection


AGENT_ID = "llm_character_agent_v0"
AGENT_NAME = "LLM Character Agent v0"
AGENT_TYPE = "llm_character"
SCORE_VERSION = "llm_character_score_v0.1.0"
PREDICTION_VERSION = "llm_character_prediction_v0.1.0"
FEATURE_VERSION = "llm_character_input_v0.1.0"
PROMPT_VERSION = "llm_character_prompt_v0.1.0"
RUN_MODE = "llm_character_prediction"

SCORE_AGENT_IDS = [
    "index_agent_v0",
    "pace_agent_v0",
    "condition_agent_v0",
    "pedigree_agent_v0",
    "workout_agent_v0",
]
MARK_LIMITS = {"◎": 1, "○": 1, "▲": 1, "△": 3, "☆": 1}
VALID_MARKS = set(MARK_LIMITS)


INDEX_CHARACTER_PROFILE = {
    "agent_id": "index_llm_character_agent_v0",
    "agent_name": "Index LLM Character Agent v0",
    "character_key": "index_character",
    "character_name": "野原 しすう",
    "nickname": "しすうちゃん",
    "primary_axis": "index",
    "article_role": "指数を主軸に、他の専門スコアも読んで予想を組み立てる指数担当キャラクター",
    "belief": "数字は嘘をつきません。でも、数字をどう読むかは、人によって変わります。",
    "speaking_style": [
        "落ち着いた敬語",
        "数字や事実から話し始め、最後に結論を述べる",
        "断定しすぎず、材料が薄い場合は正直に伝える",
        "指数を主軸にしつつ、展開・条件・血統・調教との噛み合いも見る",
    ],
    "weights": {
        "index_agent_v0": 0.60,
        "pace_agent_v0": 0.15,
        "condition_agent_v0": 0.10,
        "pedigree_agent_v0": 0.10,
        "workout_agent_v0": 0.05,
    },
}

CHARACTER_PROFILES = {
    "index": INDEX_CHARACTER_PROFILE,
    "index_character": INDEX_CHARACTER_PROFILE,
    "index_llm_character_agent_v0": INDEX_CHARACTER_PROFILE,
}


@dataclass(frozen=True)
class OllamaSettings:
    base_url: str = "http://localhost:11434"
    model: str = "gemma4:31b-cloud"
    temperature: float = 0.1
    timeout_seconds: int = 240


@dataclass(frozen=True)
class LlmCharacterSettings:
    profile: dict[str, Any]

    @property
    def agent_id(self) -> str:
        return str(self.profile["agent_id"])

    @property
    def agent_name(self) -> str:
        return str(self.profile["agent_name"])

    @property
    def character_name(self) -> str:
        return str(self.profile["character_name"])

    @property
    def character_key(self) -> str:
        return str(self.profile["character_key"])

    @property
    def primary_axis(self) -> str:
        return str(self.profile["primary_axis"])


def character_settings_from_key(character_key: str | None) -> LlmCharacterSettings:
    key = (character_key or "index").strip()
    profile = CHARACTER_PROFILES.get(key)
    if profile is None:
        available = ", ".join(sorted(CHARACTER_PROFILES))
        raise ValueError(f"Unsupported LLM character: {key}. available={available}")
    return LlmCharacterSettings(profile=profile)


class LlmCharacterAgentV0:
    def __init__(self, db_path: str | Path) -> None:
        self._db_path = str(db_path)

    def build_input(self, *, source_prediction_run_id: str, race_id: str) -> dict[str, Any]:
        return self.build_input_for_character(
            source_prediction_run_id=source_prediction_run_id,
            race_id=race_id,
            character=character_settings_from_key("index"),
        )

    def build_input_for_character(
        self,
        *,
        source_prediction_run_id: str,
        race_id: str,
        character: LlmCharacterSettings,
    ) -> dict[str, Any]:
        race = self._load_race(race_id)
        rows = self._load_score_rows(source_prediction_run_id, race_id)
        runners = build_runner_inputs(rows)
        if not runners:
            raise ValueError(f"No score rows found: prediction_run_id={source_prediction_run_id}, race_id={race_id}")
        return {
            "agent_id": character.agent_id,
            "prompt_version": PROMPT_VERSION,
            "source_prediction_run_id": source_prediction_run_id,
            "character": character.profile,
            "race": race,
            "score_agents": SCORE_AGENT_IDS,
            "runners": runners,
            "constraints": {
                "allowed_marks": sorted(VALID_MARKS),
                "mark_limits": MARK_LIMITS,
                "confidence_range": [0.0, 1.0],
                "output_json_only": True,
            },
        }

    def run_preview(
        self,
        *,
        source_prediction_run_id: str,
        race_id: str,
        ollama: OllamaSettings,
        character: LlmCharacterSettings | None = None,
    ) -> dict[str, Any]:
        character = character or character_settings_from_key("index")
        input_payload = self.build_input_for_character(
            source_prediction_run_id=source_prediction_run_id,
            race_id=race_id,
            character=character,
        )
        prompt = build_prompt(input_payload)
        text = call_ollama(ollama=ollama, prompt=prompt)
        raw_output = parse_json_response(text)
        normalized = validate_and_normalize_output(raw_output, input_payload, agent_id=character.agent_id)
        return {
            "agent_id": character.agent_id,
            "saved": False,
            "source_prediction_run_id": source_prediction_run_id,
            "race_id": race_id,
            "ollama_model": ollama.model,
            "input": input_payload,
            "llm_output": normalized,
            "validation_warnings": normalized.get("validation_warnings", []),
            "summary": build_preview_summary(normalized),
        }

    def run_and_save(
        self,
        *,
        source_prediction_run_id: str,
        race_id: str,
        ollama: OllamaSettings,
        prediction_run_id: str | None = None,
        character: LlmCharacterSettings | None = None,
    ) -> dict[str, Any]:
        character = character or character_settings_from_key("index")
        self.ensure_prediction_schema(character)
        preview = self.run_preview(
            source_prediction_run_id=source_prediction_run_id,
            race_id=race_id,
            ollama=ollama,
            character=character,
        )
        output = preview["llm_output"]
        input_payload = preview["input"]
        prediction_run_id = prediction_run_id or build_prediction_run_id(race_id)
        now = utc_now()

        score_payloads: list[tuple[Any, ...]] = []
        prediction_payloads: list[tuple[Any, ...]] = []
        field_size = len(input_payload["runners"])
        for item in output["predictions"]:
            raw_score = score_from_rank_confidence(item["predicted_rank"], item["confidence"], field_size)
            metadata = {
                "agent_layer": "llm_character_prediction",
                "character_key": character.character_key,
                "character_name": character.character_name,
                "primary_axis": character.primary_axis,
                "character_profile": character.profile,
                "source_prediction_run_id": source_prediction_run_id,
                "llm_model": ollama.model,
                "prompt_version": PROMPT_VERSION,
                "strength_score": raw_score,
                "strength_rank": item["predicted_rank"],
                "normalized_score": raw_score,
                "value_score": None,
                "value_rank": None,
                "feature_confidence": item["confidence"],
                "input_score_summary": item.get("input_score_summary", {}),
                "llm_raw_output": item,
                "validation_warnings": output.get("validation_warnings", []),
            }
            score_payloads.append(
                (
                    prediction_run_id,
                    race_id,
                    item["horse_id"],
                    character.agent_id,
                    raw_score,
                    raw_score,
                    item["predicted_rank"],
                    item["confidence"],
                    SCORE_VERSION,
                    FEATURE_VERSION,
                    now,
                    now,
                )
            )
            prediction_payloads.append(
                (
                    prediction_run_id,
                    race_id,
                    item["horse_id"],
                    character.agent_id,
                    item["mark"],
                    item["predicted_rank"],
                    item["evaluation_summary"],
                    json.dumps(metadata, ensure_ascii=False, separators=(",", ":"), sort_keys=True),
                    json.dumps(item["positive_reasons"], ensure_ascii=False),
                    json.dumps(item["negative_reasons"], ensure_ascii=False),
                    1 if item["mark"] in {"◎", "○", "▲"} else 0,
                    1 if item["mark"] == "☆" else 0,
                    0,
                    item["confidence"],
                    PREDICTION_VERSION,
                    FEATURE_VERSION,
                    now,
                    now,
                )
            )

        with sqlite_connection(self._db_path) as connection:
            connection.execute(
                """
                INSERT INTO prediction_runs (
                  prediction_run_id, race_id, prediction_version, feature_version, run_mode, status,
                  started_at, finished_at, error_message, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(prediction_run_id) DO UPDATE SET
                  prediction_version=excluded.prediction_version,
                  feature_version=excluded.feature_version,
                  run_mode=excluded.run_mode,
                  status=excluded.status,
                  started_at=excluded.started_at,
                  finished_at=excluded.finished_at,
                  error_message=excluded.error_message,
                  updated_at=excluded.updated_at
                """,
                [
                    prediction_run_id,
                    race_id,
                    PREDICTION_VERSION,
                    FEATURE_VERSION,
                    RUN_MODE,
                    "running",
                    now,
                    None,
                    None,
                    now,
                    now,
                ],
            )
            connection.execute("DELETE FROM agent_scores WHERE prediction_run_id = ? AND agent_id = ?", [prediction_run_id, character.agent_id])
            connection.execute("DELETE FROM agent_predictions WHERE prediction_run_id = ? AND agent_id = ?", [prediction_run_id, character.agent_id])
            connection.executemany(
                """
                INSERT INTO agent_scores (
                  prediction_run_id, race_id, horse_id, agent_id, raw_score, normalized_score, rank,
                  confidence, score_version, feature_version, generated_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                score_payloads,
            )
            connection.executemany(
                """
                INSERT INTO agent_predictions (
                  prediction_run_id, race_id, horse_id, agent_id, mark, predicted_rank, evaluation_summary,
                  metadata_json, positive_reasons, negative_reasons, recommended_flag, hidden_pick_flag,
                  eliminate_flag, confidence, prediction_version, feature_version, generated_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                prediction_payloads,
            )
            connection.execute(
                "UPDATE prediction_runs SET status = ?, finished_at = ?, updated_at = ? WHERE prediction_run_id = ?",
                ["succeeded", now, now, prediction_run_id],
            )
            connection.commit()

        preview["saved"] = True
        preview["prediction_run_id"] = prediction_run_id
        preview["saved_counts"] = {
            "agent_scores_count": len(score_payloads),
            "agent_predictions_count": len(prediction_payloads),
        }
        return preview

    def ensure_prediction_schema(self, character: LlmCharacterSettings | None = None) -> None:
        character = character or character_settings_from_key("index")
        now = utc_now()
        with sqlite_connection(self._db_path) as connection:
            connection.execute(PREDICTION_RUNS_DDL)
            connection.execute(PREDICTION_AGENTS_DDL)
            connection.execute(AGENT_SCORES_DDL)
            connection.execute(AGENT_PREDICTIONS_DDL)
            ensure_agent_predictions_metadata_column(connection)
            for ddl in PREDICTION_INDEXES_DDL:
                connection.execute(ddl)
            connection.execute(
                """
                INSERT INTO prediction_agents (
                  agent_id, agent_name, agent_type, description, enabled, display_order, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(agent_id) DO UPDATE SET
                  agent_name=excluded.agent_name,
                  agent_type=excluded.agent_type,
                  description=excluded.description,
                  enabled=excluded.enabled,
                  display_order=excluded.display_order,
                  updated_at=excluded.updated_at
                """,
                [
                    character.agent_id,
                    character.agent_name,
                    AGENT_TYPE,
                    f"{character.character_name} LLM character agent that receives score-agent outputs only and returns schema-validated predictions.",
                    1,
                    30,
                    now,
                    now,
                ],
            )
            connection.commit()

    def _load_race(self, race_id: str) -> dict[str, Any]:
        with sqlite_connection(self._db_path) as connection:
            row = connection.execute(
                """
                SELECT race_id, date, course_name, race_no, race_name, post_time,
                       surface, distance, track_condition, field_size
                  FROM races
                 WHERE race_id = ?
                """,
                [race_id],
            ).fetchone()
        if row is None:
            raise ValueError(f"Race not found: {race_id}")
        return dict(row)

    def _load_score_rows(self, prediction_run_id: str, race_id: str) -> list[Any]:
        placeholders = ",".join(["?"] * len(SCORE_AGENT_IDS))
        with sqlite_connection(self._db_path) as connection:
            return connection.execute(
                f"""
                SELECT
                  s.agent_id,
                  s.race_id,
                  s.horse_id,
                  s.raw_score,
                  s.normalized_score,
                  s.rank,
                  s.confidence,
                  ap.evaluation_summary,
                  ap.positive_reasons,
                  ap.negative_reasons,
                  ap.metadata_json,
                  COALESCE(e.horse_no, rc.horse_no) AS horse_no,
                  COALESCE(h.horse_name, rc.horse_name, s.horse_id) AS horse_name
                FROM agent_scores s
                LEFT JOIN agent_predictions ap
                  ON ap.prediction_run_id = s.prediction_run_id
                 AND ap.race_id = s.race_id
                 AND ap.horse_id = s.horse_id
                 AND ap.agent_id = s.agent_id
                LEFT JOIN entries e
                  ON e.race_id = s.race_id
                 AND e.horse_id = s.horse_id
                LEFT JOIN racecard_entries rc
                  ON rc.race_id = s.race_id
                 AND rc.horse_id = s.horse_id
                LEFT JOIN horses h
                  ON h.horse_id = s.horse_id
                WHERE s.prediction_run_id = ?
                  AND s.race_id = ?
                  AND s.agent_id IN ({placeholders})
                ORDER BY COALESCE(e.horse_no, rc.horse_no), s.horse_id, s.agent_id
                """,
                [prediction_run_id, race_id, *SCORE_AGENT_IDS],
            ).fetchall()


def build_runner_inputs(rows: list[Any]) -> list[dict[str, Any]]:
    by_horse: dict[str, dict[str, Any]] = {}
    for row in rows:
        horse_id = row["horse_id"]
        if horse_id not in by_horse:
            by_horse[horse_id] = {
                "horse_id": horse_id,
                "horse_number": to_int(row["horse_no"]),
                "horse_name": row["horse_name"],
                "scores": {},
            }
        by_horse[horse_id]["scores"][row["agent_id"]] = {
            "raw_score": to_float(row["raw_score"]),
            "normalized_score": to_float(row["normalized_score"]),
            "rank": to_int(row["rank"]),
            "confidence": to_float(row["confidence"], 0.0) or 0.0,
            "evaluation_summary": row["evaluation_summary"],
            "positive_reasons": parse_json_list(row["positive_reasons"]),
            "negative_reasons": parse_json_list(row["negative_reasons"]),
        }
    return sorted(by_horse.values(), key=lambda item: (item["horse_number"] or 999, item["horse_id"]))


def build_prompt(payload: dict[str, Any]) -> str:
    compact = json.dumps(payload, ensure_ascii=False, indent=2)
    character = payload.get("character") if isinstance(payload.get("character"), dict) else {}
    character_name = str(character.get("character_name") or "AI予想キャラクター")
    primary_axis = str(character.get("primary_axis") or "score_interpretation")
    weights = character.get("weights") if isinstance(character.get("weights"), dict) else {}
    return f"""あなたは競馬予想キャラクター「{character_name}」です。
以下の入力は、専門Score Agentが出したスコア・順位・confidenceのみです。
あなたはこのスコア表だけを読んで、キャラクターとして予想印をJSONで返してください。

必ず守ること:
- 出力はJSONオブジェクトのみ。Markdown、説明文、コードフェンスは禁止。
- 入力にない馬を出さない。
- 入力にない事実、騎手、調教師、過去レース名、状態断定を追加しない。
- Score Agentのスコア・順位・confidenceだけを根拠にする。
- agent_idの読み替え:
  - index_agent_v0 = 指数
  - pace_agent_v0 = 展開
  - condition_agent_v0 = 条件適性。状態面とは書かない。
  - pedigree_agent_v0 = 血統
  - workout_agent_v0 = 調教材料。状態が良いとは書かない。
- primary_axis は {primary_axis}。この軸を最も重視する。
- score weight は {json.dumps(weights, ensure_ascii=False)}。ただし機械的な足し算だけでなく、スコアの噛み合い・割り引き材料も読んで判断する。
- ◎は最大1頭、○は最大1頭、▲は最大1頭、△は最大3頭、☆は最大1頭。
- 印を付けない馬はpredictionsに含めなくてよい。
- predicted_rankは1から始め、重複させない。
- confidenceは0.0〜1.0。
- confidenceは予想としての自信度。スコアが割れている場合は下げる。
- evaluation_summaryは1文。
- positive_reasons / negative_reasons は短い日本語文字列の配列。
- evaluation_summary / reasons には、なぜその印にしたかを読者に分かる言葉で書く。
- 「スコアが高いから」だけで終わらせず、主軸スコアと補助スコアの関係を説明する。
- confidenceなどの内部フィールド名は理由文に出さない。「材料がそろっている」「材料が薄い」などに言い換える。
- 「確実」「絶対」「状態が良い」「高配当」など断定・煽りは禁止。
- 「状態面」「爆発力」「底力」「素質」「地力」「気配」など、入力スコアから直接確認できない表現は禁止。
- 「準備が整っている」「上積み」「一変」「主導権」「有利な流れ」「コース相性が良い」など、入力スコアから断定できない表現は禁止。
- pace_agent_v0 が高い場合は「展開評価が上位」とだけ書く。実際の隊列や流れは断定しない。
- workout_agent_v0 が高い場合は「調教材料が上位」とだけ書く。状態や上積みは断定しない。
- condition_agent_v0 が高い場合は「条件適性が上位」とだけ書く。コース相性が良いとは断定しない。
- 穴馬を示す場合も「一発」「爆発力」ではなく、「補助材料から押さえる」「相手候補として拾う」と書く。

出力schema:
{{
  "race_id": "{payload['race']['race_id']}",
  "agent_id": "{payload['agent_id']}",
  "predictions": [
    {{
      "horse_id": "",
      "mark": "◎",
      "predicted_rank": 1,
      "confidence": 0.0,
      "evaluation_summary": "",
      "positive_reasons": [],
      "negative_reasons": []
    }}
  ]
}}

入力JSON:
{compact}
"""


def call_ollama(*, ollama: OllamaSettings, prompt: str) -> str:
    payload = {
        "model": ollama.model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": ollama.temperature},
    }
    request = urllib.request.Request(
        url=ollama.base_url.rstrip("/") + "/api/generate",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=ollama.timeout_seconds) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Ollama request failed: {exc}") from exc
    parsed = json.loads(raw)
    text = parsed.get("response")
    if not isinstance(text, str) or not text.strip():
        raise RuntimeError("Ollama response did not include generated text.")
    return text.strip()


def parse_json_response(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", cleaned, flags=re.DOTALL)
    if fenced:
        cleaned = fenced.group(1).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end >= start:
        cleaned = cleaned[start : end + 1]
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise RuntimeError("Ollama JSON response was not an object.")
    return parsed


def validate_and_normalize_output(raw: dict[str, Any], input_payload: dict[str, Any], *, agent_id: str = AGENT_ID) -> dict[str, Any]:
    race_id = input_payload["race"]["race_id"]
    horse_by_id = {runner["horse_id"]: runner for runner in input_payload["runners"]}
    warnings: list[str] = []
    if raw.get("race_id") != race_id:
        warnings.append("race_id_mismatch_corrected")
    predictions_raw = raw.get("predictions")
    if not isinstance(predictions_raw, list):
        raise ValueError("LLM output predictions must be a list.")

    used_horses: set[str] = set()
    used_ranks: set[int] = set()
    mark_counts: dict[str, int] = {}
    predictions: list[dict[str, Any]] = []
    for item in predictions_raw:
        if not isinstance(item, dict):
            warnings.append("non_object_prediction_skipped")
            continue
        horse_id = str(item.get("horse_id") or "")
        if horse_id not in horse_by_id:
            warnings.append(f"unknown_horse_skipped:{horse_id}")
            continue
        if horse_id in used_horses:
            warnings.append(f"duplicate_horse_skipped:{horse_id}")
            continue
        mark = str(item.get("mark") or "")
        if mark not in VALID_MARKS:
            warnings.append(f"invalid_mark_skipped:{horse_id}:{mark}")
            continue
        mark_counts[mark] = mark_counts.get(mark, 0) + 1
        if mark_counts[mark] > MARK_LIMITS[mark]:
            warnings.append(f"mark_limit_exceeded_skipped:{mark}")
            continue
        predicted_rank = to_int(item.get("predicted_rank"))
        if predicted_rank is None or predicted_rank < 1:
            warnings.append(f"invalid_rank_corrected:{horse_id}")
            predicted_rank = len(predictions) + 1
        while predicted_rank in used_ranks:
            predicted_rank += 1
        confidence = clamp(to_float(item.get("confidence"), 0.0) or 0.0, 0.0, 1.0)
        runner = horse_by_id[horse_id]
        predictions.append(
            {
                "horse_id": horse_id,
                "horse_number": runner.get("horse_number"),
                "horse_name": runner.get("horse_name"),
                "mark": mark,
                "predicted_rank": predicted_rank,
                "confidence": round(confidence, 3),
                "evaluation_summary": str(item.get("evaluation_summary") or ""),
                "positive_reasons": normalize_string_list(item.get("positive_reasons")),
                "negative_reasons": normalize_string_list(item.get("negative_reasons")),
                "input_score_summary": summarize_runner_scores(runner),
            }
        )
        used_horses.add(horse_id)
        used_ranks.add(predicted_rank)

    predictions.sort(key=lambda item: (item["predicted_rank"], item["horse_number"] or 999))
    return {
        "race_id": race_id,
        "agent_id": agent_id,
        "predictions": predictions,
        "validation_warnings": warnings,
    }


def summarize_runner_scores(runner: dict[str, Any]) -> dict[str, Any]:
    return {
        agent_id: {
            "rank": score.get("rank"),
            "normalized_score": score.get("normalized_score"),
            "confidence": score.get("confidence"),
        }
        for agent_id, score in sorted((runner.get("scores") or {}).items())
    }


def build_preview_summary(output: dict[str, Any]) -> dict[str, Any]:
    return {
        "prediction_count": len(output.get("predictions") or []),
        "mark_counts": build_mark_counts(output.get("predictions") or []),
        "predictions": [
            {
                "mark": item["mark"],
                "rank": item["predicted_rank"],
                "horse_number": item.get("horse_number"),
                "horse_name": item.get("horse_name"),
                "confidence": item["confidence"],
            }
            for item in output.get("predictions") or []
        ],
    }


def build_mark_counts(predictions: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in predictions:
        mark = item.get("mark") or "(none)"
        counts[mark] = counts.get(mark, 0) + 1
    return dict(sorted(counts.items()))


def score_from_rank_confidence(rank: int, confidence: float, field_size: int) -> float:
    if field_size <= 1:
        return round(50.0 + confidence * 50.0, 3)
    rank_score = ((field_size - rank) / (field_size - 1)) * 80.0 + 10.0
    confidence_bonus = confidence * 10.0
    return round(clamp(rank_score + confidence_bonus, 0.0, 100.0), 3)


def normalize_string_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value if str(item).strip()][:5]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def parse_json_list(value: object) -> list[str]:
    if not isinstance(value, str) or not value:
        return []
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return [value]
    if isinstance(parsed, list):
        return [str(item) for item in parsed]
    return [str(parsed)]


def ensure_agent_predictions_metadata_column(connection: Any) -> None:
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(agent_predictions)").fetchall()}
    if "metadata_json" not in columns:
        connection.execute("ALTER TABLE agent_predictions ADD COLUMN metadata_json TEXT NULL")


def to_float(value: object, default: float | None = None) -> float | None:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def to_int(value: object) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def build_prediction_run_id(race_id: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"llm_character_v0_1_0_{race_id}_{stamp}"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()
