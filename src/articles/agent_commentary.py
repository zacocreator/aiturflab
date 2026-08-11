from __future__ import annotations

import json
from typing import Any

from src.articles.supervisor_commentary import build_supervisor_comment


def build_agent_commentary(agent_id: str, prediction: dict[str, object]) -> dict[str, object]:
    metadata = prediction.get("metadata")
    if not isinstance(metadata, dict):
        metadata = {}

    builders = {
        "index_agent_v0": _build_index_commentary,
        "condition_agent_v0": _build_condition_commentary,
        "pace_agent_v0": _build_pace_commentary,
        "pedigree_agent_v0": _build_pedigree_commentary,
        "workout_agent_v0": _build_workout_commentary,
        "supervisor_agent_v0": _build_supervisor_commentary,
    }
    builder = builders.get(agent_id, _build_default_commentary)
    return builder(prediction, metadata)


def _build_index_commentary(prediction: dict[str, object], metadata: dict[str, object]) -> dict[str, object]:
    points = _reason_list(prediction.get("positive_reasons"))
    negatives = _reason_list(prediction.get("negative_reasons"))

    recent_n = _fmt(metadata.get("recent_n_runs"), digits=0)
    days = _fmt(metadata.get("days_since_last_race"), digits=0)
    confidence = _fmt(metadata.get("feature_confidence"))
    value_score = _fmt(metadata.get("value_score"))
    breakdown = (
        f"近走指数 strength={_fmt(metadata.get('strength_score'))}, "
        f"近走数={recent_n}, 前走間隔={days}日, "
        f"value={value_score}, confidence={confidence}"
    )

    if not points:
        if metadata.get("recent_n_runs") is not None:
            points.append(f"近走{recent_n}走のTime Indexを評価")
        if metadata.get("value_rank") is not None:
            points.append(f"value順位={_fmt(metadata.get('value_rank'), digits=0)}")
    if metadata.get("recent_n_runs") is not None and float(metadata.get("recent_n_runs") or 0) < 3:
        negatives.append("近走サンプルが少ない")
    if metadata.get("days_since_last_race") is not None and float(metadata.get("days_since_last_race") or 0) > 365:
        negatives.append("長期休養明け")

    return _pack(points, negatives, breakdown)


def _build_condition_commentary(prediction: dict[str, object], metadata: dict[str, object]) -> dict[str, object]:
    breakdown = (
        f"距離={_fmt(metadata.get('distance_fit_score'))}, "
        f"芝/ダート={_fmt(metadata.get('surface_fit_score'))}, "
        f"コース={_fmt(metadata.get('course_fit_score'))}, "
        f"馬場={_fmt(metadata.get('going_fit_score'))}, "
        f"ローテ={_fmt(metadata.get('rotation_fit_score'))}"
    )
    points = _reason_list(prediction.get("positive_reasons"))
    negatives = _reason_list(prediction.get("negative_reasons"))
    if _num(metadata.get("same_condition_runs")):
        points.append(f"同条件実績={_fmt(metadata.get('same_condition_runs'), digits=0)}走")
    if _num(metadata.get("similar_condition_runs")):
        points.append(f"近似条件実績={_fmt(metadata.get('similar_condition_runs'), digits=0)}走")
    if _num(metadata.get("condition_feature_confidence")) is not None and _num(metadata.get("condition_feature_confidence")) <= 0.2:
        negatives.append("条件材料は薄め")
    return _pack(points, negatives, breakdown)


def _build_pace_commentary(prediction: dict[str, object], metadata: dict[str, object]) -> dict[str, object]:
    expected = metadata.get("expected_pace_type") or "-"
    preferred = metadata.get("preferred_pace_type") or "-"
    style = metadata.get("running_style_proxy") or "-"
    breakdown = (
        f"想定ペース={expected}, 得意ペース={preferred}, 脚質={style}, "
        f"pace_match={_fmt(metadata.get('pace_match_score'))}, "
        f"style_advantage={_fmt(metadata.get('style_advantage_score'))}, "
        f"front_pressure={_fmt(metadata.get('front_pressure'))}"
    )
    points = _reason_list(prediction.get("positive_reasons"))
    negatives = _reason_list(prediction.get("negative_reasons"))
    if expected != "-" and preferred != "-" and expected == preferred:
        points.append("想定ペースと得意ペースが一致")
    if _num(metadata.get("valid_pace_run_count")) is not None:
        points.append(f"ペース材料={_fmt(metadata.get('valid_pace_run_count'), digits=0)}走")
    if _num(metadata.get("pace_feature_confidence")) is not None and _num(metadata.get("pace_feature_confidence")) < 0.5:
        negatives.append("ペース材料のconfidenceは低め")
    return _pack(points, negatives, breakdown)


def _build_pedigree_commentary(prediction: dict[str, object], metadata: dict[str, object]) -> dict[str, object]:
    sire = metadata.get("sire_name") or "-"
    bms = metadata.get("broodmare_sire_name") or "-"
    breakdown = (
        f"父={sire}, 母父={bms}, "
        f"父距離={_fmt(metadata.get('sire_distance_fit_score'))}, "
        f"父馬場={_fmt(metadata.get('sire_surface_fit_score'))}, "
        f"母父距離={_fmt(metadata.get('bms_distance_fit_score'))}, "
        f"類似血統={_fmt(metadata.get('similar_pedigree_runs'), digits=0)}走"
    )
    points = _reason_list(prediction.get("positive_reasons"))
    negatives = _reason_list(prediction.get("negative_reasons"))
    if _num(metadata.get("sire_sample_count")) is not None:
        points.append(f"父産駒サンプル={_fmt(metadata.get('sire_sample_count'), digits=0)}")
    if _num(metadata.get("bms_sample_count")) is not None:
        points.append(f"母父サンプル={_fmt(metadata.get('bms_sample_count'), digits=0)}")
    if _num(metadata.get("pedigree_feature_confidence")) is not None and _num(metadata.get("pedigree_feature_confidence")) < 0.5:
        negatives.append("血統サンプルは薄め")
    return _pack(points, negatives, breakdown)


def _build_workout_commentary(prediction: dict[str, object], metadata: dict[str, object]) -> dict[str, object]:
    breakdown = (
        f"最新={metadata.get('latest_course_type') or '-'}{_fmt(metadata.get('latest_distance'), digits=0)}F "
        f"{_fmt(metadata.get('latest_time'))}, "
        f"終い3F={_fmt(metadata.get('latest_last_3f'))}, "
        f"14日={_fmt(metadata.get('workout_count_14d'), digits=0)}本, "
        f"30日={_fmt(metadata.get('workout_count_30d'), digits=0)}本, "
        f"freshness={_fmt(metadata.get('workout_freshness_score'))}, "
        f"intensity={_fmt(metadata.get('workout_intensity_score'))}"
    )
    points = _reason_list(prediction.get("positive_reasons"))
    negatives = _reason_list(prediction.get("negative_reasons"))
    comment = metadata.get("workout_comment")
    if isinstance(comment, str) and comment.strip():
        points.append(comment.strip())
    if _num(metadata.get("workout_feature_confidence")) is not None and _num(metadata.get("workout_feature_confidence")) < 0.4:
        negatives.append("調教データの充足度は低め")
    return _pack(points, negatives, breakdown)


def _build_supervisor_commentary(prediction: dict[str, object], metadata: dict[str, object]) -> dict[str, object]:
    components = metadata.get("components")
    points = _reason_list(prediction.get("positive_reasons"))
    negatives = _reason_list(prediction.get("negative_reasons"))
    if isinstance(components, dict):
        top_agents = [
            _agent_label(agent_id)
            for agent_id, component in components.items()
            if isinstance(component, dict) and component.get("rank") == 1
        ]
        if top_agents:
            points.append("1位評価: " + ", ".join(top_agents))
        low_agents = [
            _agent_label(agent_id)
            for agent_id, component in components.items()
            if isinstance(component, dict)
            and _num(component.get("prediction_confidence", component.get("confidence"))) is not None
            and _num(component.get("prediction_confidence", component.get("confidence"))) < 0.4
        ]
        if low_agents:
            negatives.append("自信度低め: " + ", ".join(low_agents))
    breakdown = (
        f"統括score={_fmt(metadata.get('supervisor_score'), metadata.get('strength_score'))}, "
        f"利用Agent={_fmt(metadata.get('available_agent_count'), digits=0)}, "
        f"1位一致={_fmt(metadata.get('agreement_rank1_count'), digits=0)}, "
        f"上位一致={_fmt(metadata.get('agreement_top3_count'), digits=0)}, "
        f"confidence={_fmt(metadata.get('supervisor_confidence'), metadata.get('feature_confidence'))}"
    )
    base_comment = build_supervisor_comment(prediction)
    packed = _pack(points, negatives, breakdown)
    if base_comment:
        packed["agent_commentary"] = base_comment + " / " + str(packed["agent_commentary"])
    return packed


def _build_default_commentary(prediction: dict[str, object], metadata: dict[str, object]) -> dict[str, object]:
    points = _reason_list(prediction.get("positive_reasons"))
    negatives = _reason_list(prediction.get("negative_reasons"))
    breakdown = (
        f"score={_fmt(metadata.get('strength_score'), prediction.get('strength_score'))}, "
        f"rank={_fmt(metadata.get('strength_rank'), prediction.get('strength_rank'), digits=0)}, "
        f"confidence={_fmt(prediction.get('confidence'))}"
    )
    return _pack(points, negatives, breakdown)


def _pack(points: list[str], negatives: list[str], breakdown: str) -> dict[str, object]:
    points = _unique_non_empty(points)
    negatives = _unique_non_empty(negatives)
    commentary_parts: list[str] = []
    if points:
        commentary_parts.append("評価: " + " / ".join(points[:3]))
    if negatives:
        commentary_parts.append("確認: " + " / ".join(negatives[:2]))
    if not commentary_parts:
        commentary_parts.append("根拠材料はスコア内訳を参照")
    return {
        "agent_commentary": "。 ".join(commentary_parts),
        "score_breakdown": breakdown,
        "evaluation_points": points,
        "negative_points": negatives,
    }


def _reason_list(value: object) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if not isinstance(value, str):
        return [str(value)]
    text = value.strip()
    if not text or text == "[]":
        return []
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        separators = [";", " / "]
        values = [text]
        for separator in separators:
            if separator in text:
                values = text.split(separator)
                break
        return [item.strip() for item in values if item.strip()]
    if isinstance(parsed, list):
        return [str(item).strip() for item in parsed if str(item).strip()]
    return [str(parsed).strip()]


def _unique_non_empty(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        cleaned = value.strip()
        if not cleaned or cleaned in seen:
            continue
        seen.add(cleaned)
        result.append(cleaned)
    return result


def _fmt(*values: object, digits: int = 1) -> str:
    for value in values:
        number = _num(value)
        if number is None:
            continue
        if digits == 0:
            return str(int(round(number)))
        return f"{number:.{digits}f}"
    return "-"


def _num(value: object) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _agent_label(agent_id: str) -> str:
    labels = {
        "index_agent_v0": "指数",
        "condition_agent_v0": "条件",
        "pace_agent_v0": "展開",
        "pedigree_agent_v0": "血統",
        "workout_agent_v0": "調教",
    }
    return labels.get(agent_id, agent_id)
