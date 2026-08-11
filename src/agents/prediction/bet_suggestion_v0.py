from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any
from uuid import uuid4

from src.agents.prediction.schema import ensure_bet_suggestion_schema
from src.articles.prediction_reader import ArticlePredictionReader
from src.common.sqlite_connection import sqlite_connection


BET_SUGGESTION_VERSION = "bet_suggestion_v0.1.0"
HONMEI_MARK = "\u25ce"
TAIKOU_MARK = "\u25cb"
VALUE_MARK = "\u25b2"
DELTA_MARK = "\u25b3"
STAR_MARK = "\u2606"


@dataclass(frozen=True)
class BetSuggestion:
    bet_suggestion_id: str
    prediction_run_id: str
    race_id: str
    agent_id: str
    bet_type: str
    selection_key: str
    stake_unit: int
    confidence: float | None
    reason: str
    odds_reference_status: str
    odds_captured_at: str | None
    odds: float | None
    odds_min: float | None
    odds_max: float | None
    expected_return_note: str | None
    metadata_json: str
    prediction_version: str


class BetSuggestionGeneratorV0:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self._db_path = db_path
        self._reader = ArticlePredictionReader(db_path)

    def preview(self, prediction_run_id: str, race_id: str, agent_id: str) -> dict[str, Any]:
        suggestions = self._build_suggestions(prediction_run_id, race_id, agent_id)
        return self._build_summary(suggestions, saved=False)

    def save(
        self,
        prediction_run_id: str,
        race_id: str,
        agent_id: str,
    ) -> dict[str, Any]:
        suggestions = self._build_suggestions(prediction_run_id, race_id, agent_id)
        now = utc_now()
        with sqlite_connection(self._db_path) as connection:
            ensure_bet_suggestion_schema(connection)
            connection.execute(
                """
                DELETE FROM bet_suggestions
                 WHERE prediction_run_id = ?
                   AND race_id = ?
                   AND agent_id = ?
                   AND prediction_version = ?
                """,
                [prediction_run_id, race_id, agent_id, BET_SUGGESTION_VERSION],
            )
            connection.executemany(
                """
                INSERT INTO bet_suggestions (
                  bet_suggestion_id, prediction_run_id, race_id, agent_id, bet_type,
                  selection_key, stake_unit, confidence, reason, odds_reference_status,
                  odds_captured_at, odds, odds_min, odds_max, expected_return_note,
                  metadata_json, prediction_version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    [
                        suggestion.bet_suggestion_id,
                        suggestion.prediction_run_id,
                        suggestion.race_id,
                        suggestion.agent_id,
                        suggestion.bet_type,
                        suggestion.selection_key,
                        suggestion.stake_unit,
                        suggestion.confidence,
                        suggestion.reason,
                        suggestion.odds_reference_status,
                        suggestion.odds_captured_at,
                        suggestion.odds,
                        suggestion.odds_min,
                        suggestion.odds_max,
                        suggestion.expected_return_note,
                        suggestion.metadata_json,
                        suggestion.prediction_version,
                        now,
                        now,
                    ]
                    for suggestion in suggestions
                ],
            )
            connection.commit()
        return self._build_summary(suggestions, saved=True)

    def _build_suggestions(self, prediction_run_id: str, race_id: str, agent_id: str) -> list[BetSuggestion]:
        source = self._reader.get_race_prediction_input(
            prediction_run_id=prediction_run_id,
            race_id=race_id,
            agent_id=agent_id,
        )
        marked = [
            row
            for row in source["predictions"]
            if row.get("mark") in {HONMEI_MARK, TAIKOU_MARK, VALUE_MARK, DELTA_MARK, STAR_MARK}
               and row.get("horse_no") is not None
        ]
        if not marked:
            return []

        honmei = _first_by_mark(marked, HONMEI_MARK)
        taikou = _first_by_mark(marked, TAIKOU_MARK)
        value = _first_by_mark(marked, VALUE_MARK)
        star = _first_by_mark(marked, STAR_MARK)
        deltas = [row for row in marked if row.get("mark") == DELTA_MARK]

        candidates: list[tuple[str, list[dict[str, Any]], int, float, str]] = []
        if honmei is not None:
            primary_partners = [row for row in [taikou, value, star, *deltas] if row is not None and row != honmei]
            honmei_conf = _to_float(honmei.get("confidence")) or 0.0
            if honmei_conf >= 0.75:
                candidates.append(
                    (
                        "WIN",
                        [honmei],
                        2,
                        min(honmei_conf, 0.85),
                        "本命の評価材料が比較的そろっているため、単勝も少し厚めに残す買い目。",
                    )
                )
            elif honmei_conf >= 0.55:
                candidates.append(
                    (
                        "PLACE",
                        [honmei],
                        1,
                        min(honmei_conf, 0.75),
                        "本命評価は置きつつ、信頼度は中位のため複勝でリスクを抑える買い目。",
                    )
                )

            for partner in primary_partners[:4]:
                candidates.append(
                    (
                        "WIDE",
                        [honmei, partner],
                        1,
                        _confidence(honmei, partner, base=0.58),
                        "本命を軸に、相手候補を広めに拾うワイド。オッズは取得時点の参考値です。",
                    )
                )
            if taikou is not None and value is not None:
                candidates.append(
                    (
                        "WIDE",
                        [taikou, value],
                        1,
                        _confidence(taikou, value, base=0.5),
                        "本命以外の上位評価も接近しているため、対抗と単穴の組み合わせも押さえます。",
                    )
                )
            if taikou is not None:
                candidates.append(
                    (
                        "QUINELLA",
                        [honmei, taikou],
                        1,
                        _confidence(honmei, taikou, base=0.52),
                        "本命と対抗の組み合わせ。直前オッズではなく参考オッズ前提です。",
                    )
                )
            trio_pool = [row for row in [honmei, taikou, value, star, *deltas] if row is not None]
            if len(trio_pool) >= 3:
                candidates.append(
                    (
                        "TRIO",
                        trio_pool[:3],
                        1,
                        min(_average_confidence(trio_pool[:3]), 0.55),
                        "印上位3頭の三連複候補。点数を増やしすぎないMVP案です。",
                    )
                )
            if len(trio_pool) >= 4:
                candidates.append(
                    (
                        "TRIO",
                        [honmei, trio_pool[1], trio_pool[3]],
                        1,
                        min(_average_confidence([honmei, trio_pool[1], trio_pool[3]]), 0.5),
                        "本命を軸にしつつ、連下評価まで1頭広げる三連複の押さえです。",
                    )
                )
            if star is not None and honmei_conf >= 0.45:
                candidates.append(
                    (
                        "WIDE",
                        [honmei, star],
                        1,
                        _confidence(honmei, star, base=0.42),
                        "☆は勝ち切りまでは強調せず、本命とのワイドで軽く拾う位置づけです。",
                    )
                )
        else:
            top = marked[:4]
            for pair in _pairs(top[:3]):
                candidates.append(
                    (
                        "WIDE",
                        list(pair),
                        1,
                        _confidence(pair[0], pair[1], base=0.45),
                        "◎不在のため上位候補同士をワイドで薄く見るMVP買い目。",
                    )
                )
            if len(top) >= 3:
                candidates.append(
                    (
                        "TRIO",
                        top[:3],
                        1,
                        min(_average_confidence(top[:3]), 0.45),
                        "◎不在のため上位候補3頭の参考三連複候補。",
                    )
                )

        latest_odds = self._load_latest_odds(race_id)
        suggestions: list[BetSuggestion] = []
        seen: set[tuple[str, str]] = set()
        for bet_type, horses, stake_unit, confidence, reason in candidates:
            selection_key = normalize_selection_key([int(row["horse_no"]) for row in horses])
            key = (bet_type, selection_key)
            if key in seen:
                continue
            seen.add(key)
            odds_row = latest_odds.get(key)
            odds_status = "reference_available" if odds_row is not None else "no_reference_odds"
            captured_at = None if odds_row is None else odds_row["captured_at"]
            odds = None if odds_row is None else _to_float(odds_row["odds"], odds_row["win_odds"])
            odds_min = None if odds_row is None else _to_float(odds_row["place_odds_min"])
            odds_max = None if odds_row is None else _to_float(odds_row["place_odds_max"])
            suggestions.append(
                BetSuggestion(
                    bet_suggestion_id=f"bet_{race_id}_{bet_type.lower()}_{selection_key.replace('|', '')}_{uuid4().hex[:8]}",
                    prediction_run_id=prediction_run_id,
                    race_id=race_id,
                    agent_id=agent_id,
                    bet_type=bet_type,
                    selection_key=selection_key,
                    stake_unit=stake_unit,
                    confidence=round(confidence, 3),
                    reason=reason,
                    odds_reference_status=odds_status,
                    odds_captured_at=captured_at,
                    odds=odds,
                    odds_min=odds_min,
                    odds_max=odds_max,
                    expected_return_note=build_expected_return_note(bet_type, odds, odds_min, odds_max, captured_at),
                    metadata_json=json.dumps(
                        {
                            "horses": [
                                {
                                    "horse_no": row.get("horse_no"),
                                    "horse_id": row.get("horse_id"),
                                    "horse_name": row.get("horse_name"),
                                    "mark": row.get("mark"),
                                    "rank": row.get("strength_rank"),
                                    "score": row.get("strength_score"),
                                    "confidence": row.get("confidence"),
                                }
                                for row in horses
                            ],
                            "odds_timing_note": "記事用途では前日または当日朝時点の参考オッズになる可能性があるため、直前オッズ前提の期待値最適化は行わない。",
                        },
                        ensure_ascii=False,
                    ),
                    prediction_version=BET_SUGGESTION_VERSION,
                )
            )
        return suggestions

    def _load_latest_odds(self, race_id: str) -> dict[tuple[str, str], Any]:
        with sqlite_connection(self._db_path) as connection:
            ensure_bet_suggestion_schema(connection)
            rows = connection.execute(
                """
                SELECT o.*
                  FROM odds_snapshots o
                  INNER JOIN (
                    SELECT race_id, bet_type, selection_key, MAX(captured_at) AS captured_at
                      FROM odds_snapshots
                     WHERE race_id = ?
                     GROUP BY race_id, bet_type, selection_key
                  ) latest
                    ON latest.race_id = o.race_id
                   AND latest.bet_type = o.bet_type
                   AND latest.selection_key = o.selection_key
                   AND latest.captured_at = o.captured_at
                 WHERE o.race_id = ?
                """,
                [race_id, race_id],
            ).fetchall()
        return {(row["bet_type"], row["selection_key"]): row for row in rows}

    @staticmethod
    def _build_summary(suggestions: list[BetSuggestion], *, saved: bool) -> dict[str, Any]:
        by_type: dict[str, int] = {}
        odds_status: dict[str, int] = {}
        for suggestion in suggestions:
            by_type[suggestion.bet_type] = by_type.get(suggestion.bet_type, 0) + 1
            odds_status[suggestion.odds_reference_status] = odds_status.get(suggestion.odds_reference_status, 0) + 1
        return {
            "saved": saved,
            "suggestion_count": len(suggestions),
            "bet_type_counts": by_type,
            "odds_reference_status_counts": odds_status,
            "suggestions": [asdict(suggestion) for suggestion in suggestions],
        }


def normalize_selection_key(horse_numbers: list[int]) -> str:
    return "|".join(f"{number:02d}" for number in sorted(horse_numbers))


def build_expected_return_note(
    bet_type: str,
    odds: float | None,
    odds_min: float | None,
    odds_max: float | None,
    captured_at: str | None,
) -> str:
    if odds is None and odds_min is None and odds_max is None:
        return "対応する参考オッズは未取得です。買い目は予想印からの仮案です。"
    if odds_min is not None or odds_max is not None:
        return f"参考オッズ {odds_min or '-'}〜{odds_max or '-'}倍。取得時点: {captured_at or '不明'}。"
    return f"参考オッズ {odds}倍。取得時点: {captured_at or '不明'}。"


def _first_by_mark(rows: list[dict[str, Any]], mark: str) -> dict[str, Any] | None:
    for row in rows:
        if row.get("mark") == mark:
            return row
    return None


def _pairs(rows: list[dict[str, Any]]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    result: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for index, left in enumerate(rows):
        for right in rows[index + 1:]:
            result.append((left, right))
    return result


def _confidence(*rows: dict[str, Any], base: float) -> float:
    if not rows:
        return base
    return max(0.0, min(0.9, base * 0.5 + _average_confidence(list(rows)) * 0.5))


def _average_confidence(rows: list[dict[str, Any]]) -> float:
    values = [_to_float(row.get("confidence")) for row in rows]
    clean = [value for value in values if value is not None]
    if not clean:
        return 0.0
    return sum(clean) / len(clean)


def _to_float(*values: Any) -> float | None:
    for value in values:
        if value is None:
            continue
        try:
            return float(value)
        except (TypeError, ValueError):
            continue
    return None


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()
