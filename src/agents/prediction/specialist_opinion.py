from __future__ import annotations

from typing import Any


HONMEI_MARK = "\u25ce"
TAIKOU_MARK = "\u25cb"
THIRD_MARK = "\u25b2"
RENBAN_MARK = "\u25b3"
STAR_MARK = "\u2606"


def build_rank_mark(rank: int | None, confidence: float, *, star: bool = False) -> str | None:
    if rank is None or confidence < 0.3:
        return None
    if rank == 1 and confidence >= 0.6:
        return HONMEI_MARK
    if rank == 2:
        return TAIKOU_MARK
    if rank == 3:
        return THIRD_MARK
    if rank in {4, 5}:
        return RENBAN_MARK
    if star and rank <= 8 and confidence >= 0.6:
        return STAR_MARK
    return None


def build_common_metadata(
    *,
    raw_score: float | None,
    normalized_score: float | None,
    rank: int | None,
    feature_confidence: float,
    agent_score_key: str,
    agent_rank_key: str,
    extra: dict[str, Any],
) -> dict[str, Any]:
    metadata = {
        "strength_score": raw_score,
        "strength_rank": rank,
        "normalized_score": normalized_score,
        "value_score": None,
        "value_rank": None,
        "feature_confidence": feature_confidence,
        agent_score_key: raw_score,
        agent_rank_key: rank,
    }
    metadata.update(extra)
    return metadata


def format_optional_float(value: float | None) -> str:
    if value is None:
        return "unknown"
    return f"{value:.1f}"

