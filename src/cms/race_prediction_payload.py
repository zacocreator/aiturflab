from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from src.cms.wordpress_client import build_wordpress_post_payload


RACE_STATUS_LABELS = {
    "scheduled": "準備中",
    "published": "予想公開中",
    "finalized": "結果確定",
}

MARK_META = {
    "◎": ("honmei", "本命"),
    "○": ("taikou", "対抗"),
    "▲": ("tannan", "単穴"),
    "△": ("renka", "連下"),
    "☆": ("ana", "穴"),
}

BET_META = {
    "単勝": ("win", "単勝"),
    "複勝": ("place", "複勝"),
    "馬連": ("quinella", "馬連"),
    "馬単": ("exacta", "馬単"),
    "ワイド": ("wide", "ワイド"),
    "三連複": ("trio", "三連複"),
    "三連単": ("trifecta", "三連単"),
}


@dataclass(frozen=True)
class RacePredictionPayloadContext:
    post_status: str = "draft"
    race_status: str = "published"
    linked_character_id: int | None = None
    update_time: str | None = None


def build_race_prediction_rest_payload(
    *,
    article_payload: dict[str, Any],
    markdown: str,
    context: RacePredictionPayloadContext,
) -> dict[str, Any]:
    """Convert internal structured article JSON into WordPress race_prediction REST payload."""
    linked_character_id = context.linked_character_id
    if linked_character_id is None:
        raise ValueError("_aikl_linked_character_id is required for race_prediction publishing.")

    race_status = context.race_status
    if race_status not in RACE_STATUS_LABELS:
        raise ValueError(f"Invalid race_status: {race_status}")

    title = build_title(article_payload)
    slug = build_slug(article_payload)
    excerpt = build_excerpt(article_payload)
    meta = build_aikl_meta(
        article_payload=article_payload,
        linked_character_id=linked_character_id,
        race_status=race_status,
        update_time=context.update_time,
    )
    return build_wordpress_post_payload(
        title=title,
        content_markdown=markdown,
        status=context.post_status,
        slug=slug,
        excerpt=excerpt,
        meta=meta,
    )


def build_aikl_meta(
    *,
    article_payload: dict[str, Any],
    linked_character_id: int,
    race_status: str,
    update_time: str | None = None,
) -> dict[str, Any]:
    confidence = _as_dict(article_payload.get("confidence"))
    confidence_score = _to_int(
        confidence.get("score")
        or article_payload.get("confidence_percent")
        or 0
    )
    race_number = _race_number_label(article_payload.get("race_number"))
    distance = _distance_label(article_payload.get("distance"))
    now = update_time or datetime.now().strftime("%Y-%m-%d %H:%M")

    return {
        "_aikl_linked_character_id": int(linked_character_id),
        "_aikl_race_date": _string(article_payload.get("race_date") or article_payload.get("race_date_iso")),
        "_aikl_race_grade": _string(article_payload.get("grade_badge") or article_payload.get("grade")),
        "_aikl_race_venue": _string(article_payload.get("racecourse")),
        "_aikl_race_number": race_number,
        "_aikl_race_surface": _string(article_payload.get("surface")),
        "_aikl_race_distance": distance,
        "_aikl_race_post_time": _string(article_payload.get("start_time")),
        "_aikl_race_weather": _string(article_payload.get("weather")),
        "_aikl_race_track_condition": _string(article_payload.get("track_condition")),
        "_aikl_race_runner_count": _to_int(article_payload.get("field_size") or 0),
        "_aikl_race_pace": _string(_extract_race_pace(article_payload)),
        "_aikl_race_status": race_status,
        "_aikl_race_status_label": RACE_STATUS_LABELS[race_status],
        "_aikl_race_update_time": now,
        "_aikl_race_notice": _build_notice(article_payload, race_status),
        "_aikl_race_confidence_summary": _string(confidence.get("reason")),
        "_aikl_race_confidence_score": confidence_score,
        "_aikl_race_commentary": _normalized_race_highlight(article_payload),
        "_aikl_race_review": _string(article_payload.get("review")),
        "_aikl_race_conclusion": _string(article_payload.get("summary")),
        "_aikl_race_picks_json": json.dumps(_build_picks(article_payload), ensure_ascii=False),
        "_aikl_race_entries_json": json.dumps(_build_entries(article_payload), ensure_ascii=False),
        "_aikl_race_results_json": json.dumps(_build_results(article_payload), ensure_ascii=False),
        "_aikl_race_bets_json": json.dumps(_build_bets(article_payload), ensure_ascii=False),
    }


def build_title(payload: dict[str, Any]) -> str:
    title = _string(payload.get("title")).strip()
    if title:
        return title
    date = _string(payload.get("race_date") or payload.get("race_date_iso"))
    venue = _string(payload.get("racecourse"))
    race_number = _race_number_label(payload.get("race_number"))
    race_name = _string(payload.get("race_name")) or "レース"
    return f"{date} {venue} {race_number} {race_name} 予想".strip()


def build_slug(payload: dict[str, Any]) -> str:
    metadata = _as_dict(payload.get("metadata"))
    agent_id = _string(metadata.get("agent_id") or metadata.get("character_key")).strip()
    race_id = _string(payload.get("race_id")).strip()
    raw = race_id if not agent_id else f"{race_id}-{agent_id}"
    return re.sub(r"[^0-9A-Za-z_-]+", "-", raw).strip("-").lower()


def build_excerpt(payload: dict[str, Any]) -> str:
    highlight = _normalized_race_highlight(payload)
    if highlight:
        return highlight[:120]
    venue = _string(payload.get("racecourse"))
    race_number = _race_number_label(payload.get("race_number"))
    race_name = _string(payload.get("race_name")) or "レース"
    return f"{venue} {race_number} {race_name} のAI予想です。".strip()


def resolve_linked_character_id(
    *,
    article_payload: dict[str, Any],
    character_ids: dict[str, Any],
    explicit_character_id: int | None = None,
) -> int:
    if explicit_character_id is not None:
        return int(explicit_character_id)

    metadata = _as_dict(article_payload.get("metadata"))
    candidates = [
        metadata.get("agent_id"),
        metadata.get("character_key"),
        article_payload.get("agent_id"),
        article_payload.get("character_key"),
    ]
    for candidate in candidates:
        key = _string(candidate).strip()
        if key and key in character_ids:
            return int(character_ids[key])

    available = ", ".join(sorted(str(key) for key in character_ids.keys())) or "(none)"
    requested = ", ".join(_string(item) for item in candidates if _string(item))
    raise ValueError(
        "Unable to resolve _aikl_linked_character_id. "
        f"requested=[{requested}], available CharacterIds=[{available}]"
    )


def validate_aikl_payload(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    meta = payload.get("meta")
    if not isinstance(meta, dict):
        return ["payload.meta is required."]
    required = [
        "_aikl_linked_character_id",
        "_aikl_race_date",
        "_aikl_race_venue",
        "_aikl_race_number",
        "_aikl_race_surface",
        "_aikl_race_distance",
        "_aikl_race_status",
        "_aikl_race_picks_json",
        "_aikl_race_results_json",
        "_aikl_race_bets_json",
    ]
    for key in required:
        if key not in meta or meta[key] in (None, ""):
            errors.append(f"meta.{key} is required.")
    for key in ["_aikl_race_picks_json", "_aikl_race_entries_json", "_aikl_race_results_json", "_aikl_race_bets_json"]:
        value = meta.get(key)
        if value is None and key == "_aikl_race_entries_json":
            continue
        if not isinstance(value, str):
            errors.append(f"meta.{key} must be a JSON string.")
            continue
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError as exc:
            errors.append(f"meta.{key} is not valid JSON: {exc}")
            continue
        if not isinstance(parsed, list):
            errors.append(f"meta.{key} must encode a JSON array.")
    return errors


def _build_picks(payload: dict[str, Any]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    marks = payload.get("marks")
    if not isinstance(marks, list):
        return result
    for index, raw in enumerate(marks, start=1):
        if not isinstance(raw, dict):
            continue
        mark = _normalize_mark(raw.get("mark"))
        pick_type, label = MARK_META.get(mark, ("renka", "連下"))
        confidence_percent = _to_int(
            raw.get("confidence_percent")
            or raw.get("confidence")
            or _as_dict(payload.get("confidence")).get("score")
            or 0
        )
        result.append(
            {
                "sort": index,
                "type": pick_type,
                "label": label,
                "mark": mark,
                "horse_number": _string(raw.get("horse_number")),
                "horse_name": _string(raw.get("horse_name")),
                "comment": _string(raw.get("reason") or raw.get("comment")),
                "confidence_code": _confidence_code(confidence_percent),
                "confidence_percent": confidence_percent,
                "scores": _build_pick_scores(raw),
            }
        )
    return result


def _build_pick_scores(mark: dict[str, Any]) -> dict[str, Any]:
    score_breakdown = mark.get("score_breakdown")
    score_map: dict[str, Any] = {}
    if isinstance(score_breakdown, list):
        for item in score_breakdown:
            if isinstance(item, dict):
                key = _string(item.get("key") or item.get("agent_id") or item.get("name")).lower()
                score_map[key] = item.get("score")

    def get_score(*keys: str) -> int | float | None:
        for key in keys:
            if key in mark and mark[key] is not None:
                return _to_number_or_none(mark[key])
            if key in score_map:
                return _to_number_or_none(score_map[key])
        return None

    return {
        "total": get_score("total_score", "score", "normalized_score"),
        "index": get_score("index_score", "index", "index_agent_v0"),
        "bloodline": get_score("bloodline_score", "bloodline", "pedigree_score", "pedigree", "pedigree_agent_v0", "condition_agent_v0"),
        "pace": get_score("pace_score", "pace", "pace_agent_v0"),
        "training": get_score("training_score", "training", "workout_score", "workout", "workout_agent_v0"),
        "axis": get_score("axis_score", "axis"),
        "value": get_score("value_score", "value"),
    }


def _build_entries(payload: dict[str, Any]) -> list[dict[str, Any]]:
    rows = _first_list(payload, ["entries_data", "entries", "runners", "racecard_entries", "all_runners"])
    if not rows:
        return _build_entries_from_marks(payload)

    mark_lookup = {
        _entry_horse_number(row): row
        for row in payload.get("marks", [])
        if isinstance(row, dict) and _entry_horse_number(row)
    }
    result: list[dict[str, Any]] = []
    for index, raw in enumerate(rows, start=1):
        if not isinstance(raw, dict):
            continue
        horse_number = _entry_horse_number(raw)
        mark_row = mark_lookup.get(horse_number, {})
        scores = _build_entry_scores(raw, mark_row)
        result.append(
            {
                "sort": _to_int(raw.get("sort") or raw.get("rank") or index),
                "mark": _normalize_mark(raw.get("mark") or raw.get("symbol") or mark_row.get("mark")),
                "frame_number": _string(raw.get("frame_number") or raw.get("frame_no") or raw.get("bracket_number") or raw.get("waku")),
                "horse_number": horse_number,
                "horse_name": _string(raw.get("horse_name") or raw.get("name")),
                "jockey_name": _string(raw.get("jockey_name") or raw.get("jockey")),
                "scores": scores,
                "past_performances": _build_past_performances(raw),
            }
        )
    return result


def _build_entries_from_marks(payload: dict[str, Any]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for index, raw in enumerate(payload.get("marks", []), start=1):
        if not isinstance(raw, dict):
            continue
        result.append(
            {
                "sort": index,
                "mark": _normalize_mark(raw.get("mark") or raw.get("symbol")),
                "frame_number": _string(raw.get("frame_number") or raw.get("frame_no") or raw.get("bracket_number") or raw.get("waku")),
                "horse_number": _entry_horse_number(raw),
                "horse_name": _string(raw.get("horse_name") or raw.get("name")),
                "jockey_name": _string(raw.get("jockey_name") or raw.get("jockey")),
                "scores": _build_entry_scores(raw, {}),
                "past_performances": _build_past_performances(raw),
            }
        )
    return result


def _build_entry_scores(row: dict[str, Any], mark_row: dict[str, Any]) -> dict[str, Any]:
    scores = row.get("scores")
    score_map = scores if isinstance(scores, dict) else {}
    breakdown_score_map = _score_breakdown_map(row.get("score_breakdown"))
    mark_scores = mark_row.get("scores")
    mark_score_map = mark_scores if isinstance(mark_scores, dict) else {}
    mark_breakdown_score_map = _score_breakdown_map(mark_row.get("score_breakdown"))
    pick_scores = _build_pick_scores(mark_row) if mark_row else {}

    def get_score(*keys: str) -> int | float | None:
        for key in keys:
            for source in [row, score_map, breakdown_score_map, mark_row, mark_score_map, mark_breakdown_score_map, pick_scores]:
                if key in source and source[key] is not None:
                    return _to_number_or_none(source[key])
        return None

    return {
        "total": get_score("total", "total_score", "score", "normalized_score"),
        "index": get_score("index", "index_score", "time_index", "time_index_score", "speed"),
        "bloodline": get_score("bloodline", "bloodline_score", "pedigree", "pedigree_score", "axis", "axis_score", "suitability"),
        "pace": get_score("pace", "pace_score", "spurt"),
        "training": get_score("training", "training_score", "workout", "workout_score", "value", "value_score"),
    }


def _score_breakdown_map(value: Any) -> dict[str, Any]:
    if not isinstance(value, list):
        return {}
    result: dict[str, Any] = {}
    agent_key_map = {
        "index_agent_v0": "index",
        "pace_agent_v0": "pace",
        "pedigree_agent_v0": "bloodline",
        "condition_agent_v0": "bloodline",
        "workout_agent_v0": "training",
    }
    for item in value:
        if not isinstance(item, dict):
            continue
        score = item.get("score")
        agent_id = _string(item.get("agent_id"))
        mapped_key = agent_key_map.get(agent_id)
        if mapped_key == "bloodline" and agent_id == "pedigree_agent_v0" and score is not None:
            result[mapped_key] = score
        elif mapped_key and score is not None and mapped_key not in result:
            result[mapped_key] = score
    return result


def _build_past_performances(row: dict[str, Any]) -> list[dict[str, Any]]:
    past_rows = _first_list(row, ["past_performances", "past_runs", "recent_runs", "form"])
    result: list[dict[str, Any]] = []
    for raw in past_rows[:5]:
        if not isinstance(raw, dict):
            continue
        result.append(
            {
                "date": _string(raw.get("date") or raw.get("race_date")),
                "rating": _string(raw.get("rating") or raw.get("grade") or raw.get("class")),
                "venue": _string(raw.get("venue") or raw.get("course")),
                "surface": _string(raw.get("surface") or raw.get("track_type")),
                "distance": _distance_label(raw.get("distance")),
                "condition": _string(raw.get("condition") or raw.get("track_condition") or raw.get("going")),
                "place": _format_place(raw.get("place") or raw.get("finish") or raw.get("finish_position")),
                "margin": _format_margin(raw.get("margin") or raw.get("difference") or raw.get("time_diff")),
                "score": _string(raw.get("score") or raw.get("index") or raw.get("time_index_score")),
            }
        )
    return result


def _build_bets(payload: dict[str, Any]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    bets = payload.get("bets")
    if not isinstance(bets, list):
        return result
    for index, raw in enumerate(bets, start=1):
        if not isinstance(raw, dict):
            continue
        internal_type = _string(raw.get("bet_type") or raw.get("type"))
        bet_type, label = BET_META.get(internal_type, ("wide", internal_type or "ワイド"))
        result.append(
            {
                "sort": index,
                "type": bet_type,
                "type_label": label,
                "ticket": _format_ticket(raw.get("selections")),
                "stake": _to_int(raw.get("amount") or raw.get("stake") or 0),
                "result": _string(raw.get("result") or "pending"),
                "result_label": _string(raw.get("result_label")),
                "payout": _to_int(raw.get("payout") or 0),
                "comment": _string(raw.get("reason") or raw.get("comment")),
            }
        )
    return result


def _build_results(payload: dict[str, Any]) -> list[dict[str, Any]]:
    rows = payload.get("results")
    if not isinstance(rows, list):
        return []
    result: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        result.append(
            {
                "place": _to_int(row.get("place") or row.get("finish_position") or 0),
                "horse_number": _string(row.get("horse_number")),
                "horse_name": _string(row.get("horse_name")),
                "popular": _to_int(row.get("popular") or row.get("popularity") or 0),
                "odds": _to_number_or_none(row.get("odds") or row.get("win_odds")),
                "mark": _normalize_mark(row.get("mark")),
            }
        )
    return result


def _format_ticket(selections: Any) -> str:
    if not isinstance(selections, list):
        return _string(selections)
    horse_numbers: list[str] = []
    for selection in selections:
        if isinstance(selection, dict):
            horse_numbers.append(_string(selection.get("horse_number")))
        else:
            horse_numbers.append(_string(selection))
    return "-".join(item for item in horse_numbers if item)


def _first_list(payload: dict[str, Any], keys: list[str]) -> list[Any]:
    for key in keys:
        value = payload.get(key)
        if isinstance(value, list):
            return value
    return []


def _entry_horse_number(row: dict[str, Any]) -> str:
    return _string(row.get("horse_number") or row.get("horse_no") or row.get("number") or row.get("num"))


def _format_place(value: Any) -> str:
    text = _string(value).strip()
    if not text:
        return ""
    if text.endswith("着"):
        return text
    number = _to_int(text)
    return f"{number}着" if number > 0 else text


def _format_margin(value: Any) -> str:
    text = _string(value).strip()
    if not text:
        return ""
    return text.replace("秒", "").strip()


def _extract_race_pace(payload: dict[str, Any]) -> str:
    for key in ["race_pace", "pace", "pace_summary"]:
        value = payload.get(key)
        if value:
            return _string(value)
    metadata = _as_dict(payload.get("metadata"))
    return _string(metadata.get("race_pace") or metadata.get("pace_summary"))


def _build_notice(payload: dict[str, Any], race_status: str) -> str:
    metadata = _as_dict(payload.get("metadata"))
    odds_note = _string(metadata.get("odds_note") or payload.get("odds_note"))
    if race_status == "published":
        base = "AI予想データ更新済み。結果確定前の予想です。"
    elif race_status == "scheduled":
        base = "予想準備中です。"
    else:
        base = "公式結果反映済みです。"
    return f"{base} {odds_note}".strip()


def _normalized_race_highlight(payload: dict[str, Any]) -> str:
    text = " ".join(_string(payload.get("race_highlight")).split())
    invalid_markers = [
        "1. レース基本情報",
        "2. このレースの見どころ",
        "3. 最終予想印",
        "4. 予想の結論",
        "5. 印を付けた馬の根拠",
        "6. 買い目",
        "7. 自信度",
        "予想担当:",
        "合計購入金額:",
    ]
    if text and len(text) <= 220 and not any(marker in text for marker in invalid_markers):
        return text
    venue = _string(payload.get("racecourse"))
    race_number = _race_number_label(payload.get("race_number"))
    race_name = _string(payload.get("race_name")) or "レース"
    return f"{venue} {race_number} {race_name}は、条件適性と展開の見立てが焦点です。".strip()


def _normalize_mark(value: Any) -> str:
    text = _string(value).strip()
    for mark in MARK_META:
        if mark in text:
            return mark
    if text:
        return text[:1]
    return ""


def _confidence_code(percent: int) -> str:
    if percent >= 80:
        return "high"
    if percent >= 40:
        return "mid"
    return "low"


def _race_number_label(value: Any) -> str:
    text = _string(value).strip()
    if not text:
        return ""
    if text.endswith("R"):
        return text
    return f"{_to_int(text)}R"


def _distance_label(value: Any) -> str:
    text = _string(value).strip()
    if not text:
        return ""
    if text.endswith("m"):
        return text
    return f"{_to_int(text)}m"


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _string(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def _to_int(value: Any) -> int:
    try:
        if value is None or value == "":
            return 0
        return int(float(str(value).replace(",", "")))
    except (TypeError, ValueError):
        return 0


def _to_number_or_none(value: Any) -> int | float | None:
    try:
        if value is None or value == "":
            return None
        number = float(str(value).replace(",", ""))
    except (TypeError, ValueError):
        return None
    return int(number) if number.is_integer() else round(number, 3)
