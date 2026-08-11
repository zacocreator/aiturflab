from __future__ import annotations


def build_supervisor_comment(prediction: dict[str, object]) -> str | None:
    components = prediction.get("agent_components")
    if not isinstance(components, dict):
        return None

    rank1_agents: list[str] = []
    top3_agents: list[str] = []
    low_confidence_agents: list[str] = []
    for agent_id, payload in components.items():
        if not isinstance(payload, dict):
            continue
        rank = _to_int(payload.get("rank"))
        evidence = _to_float(payload.get("evidence_confidence")) or 0.0
        prediction_confidence = _to_float(payload.get("prediction_confidence")) or 0.0

        if rank == 1:
            rank1_agents.append(agent_id)
        if rank is not None and rank <= 3:
            top3_agents.append(agent_id)
        if evidence < 0.3 or prediction_confidence < 0.3:
            low_confidence_agents.append(agent_id)

    parts: list[str] = []
    if rank1_agents:
        parts.append("1位評価: " + ", ".join(format_agent_name(agent_id) for agent_id in sorted(rank1_agents)))
    if top3_agents:
        parts.append("上位評価: " + ", ".join(format_agent_name(agent_id) for agent_id in sorted(top3_agents)))
    if not rank1_agents and not top3_agents:
        parts.append("専門Agentの上位一致は弱め")
    if low_confidence_agents:
        parts.append("材料薄め: " + ", ".join(format_agent_name(agent_id) for agent_id in sorted(low_confidence_agents)))
    return " / ".join(parts)


def format_agent_name(agent_id: str) -> str:
    mapping = {
        "index_agent_v0": "指数",
        "condition_agent_v0": "条件",
        "pace_agent_v0": "展開",
        "pedigree_agent_v0": "血統",
        "workout_agent_v0": "調教",
    }
    return mapping.get(agent_id, agent_id)


def _to_int(value: object) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _to_float(value: object) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
