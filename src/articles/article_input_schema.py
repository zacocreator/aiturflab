from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class ArticleRaceInput:
    race_id: str
    date: str
    course_name: str
    race_number: int
    race_name: str
    surface: str
    distance: int
    track_condition: str


@dataclass(frozen=True)
class ArticleMarkedHorse:
    mark: str | None
    horse_id: str
    horse_name: str
    popularity: int | None
    win_odds: float | None
    strength_score: float | None
    strength_rank: int | None
    value_score: float | None
    value_rank: int | None
    confidence: float | None
    evaluation_summary: str | None
    positive_reasons: str | None
    negative_reasons: str | None
    workout_feature_confidence: float | None = None
    workout_comment: str | None = None
    workout_supplement: str | None = None
    agent_components: dict[str, Any] | None = None
    supervisor_comment: str | None = None
    agent_commentary: str | None = None
    score_breakdown: str | None = None
    evaluation_points: list[str] | None = None
    negative_points: list[str] | None = None


@dataclass(frozen=True)
class ArticleContext:
    has_honmei: bool
    has_value_pick: bool
    low_confidence_race: bool
    new_horse_heavy_race: bool
    recommended_summary: str
    caution_summary: str


@dataclass(frozen=True)
class ArticleBetSuggestion:
    bet_type: str
    selection_key: str
    horse_names: list[str]
    stake_unit: int
    confidence: float | None
    reason: str | None
    odds_reference_status: str
    odds_captured_at: str | None
    odds: float | None
    odds_min: float | None
    odds_max: float | None
    expected_return_note: str | None


@dataclass(frozen=True)
class ArticleInput:
    prediction_run_id: str
    agent_id: str
    race: ArticleRaceInput
    marked_horses: list[ArticleMarkedHorse]
    article_context: ArticleContext
    bet_suggestions: list[ArticleBetSuggestion] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
