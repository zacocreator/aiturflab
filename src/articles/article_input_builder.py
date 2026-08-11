from __future__ import annotations

from pathlib import Path

from src.articles.article_input_schema import (
    ArticleBetSuggestion,
    ArticleContext,
    ArticleInput,
    ArticleMarkedHorse,
    ArticleRaceInput,
)
from src.articles.agent_commentary import build_agent_commentary
from src.articles.prediction_reader import ArticlePredictionReader
from src.articles.supervisor_commentary import build_supervisor_comment
from src.agents.prediction.schema import ensure_bet_suggestion_schema
from src.common.sqlite_connection import sqlite_connection
from src.features.workout import build_workout_supplement
from src.features.workout.repository import WorkoutRepository


HONMEI_MARK = "\u25ce"
VALUE_MARKS = {"\u25b2", "\u2606"}
VISIBLE_MARKS = [HONMEI_MARK, "\u25cb", "\u25b2", "\u25b3", "\u2606"]
WORKOUT_FEATURE_VERSION = "feature_v0.2.0"


class ArticleInputBuilder:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self._db_path = db_path
        self._reader = ArticlePredictionReader(db_path)
        self._workout_repository = WorkoutRepository(db_path)

    def build(
        self,
        prediction_run_id: str,
        race_id: str,
        agent_id: str = "index_agent_v0",
    ) -> ArticleInput:
        source = self._reader.get_race_prediction_input(
            prediction_run_id=prediction_run_id,
            race_id=race_id,
            agent_id=agent_id,
        )
        race = source["race"]
        predictions = source["predictions"]
        workout_features = {}
        if agent_id == "workout_agent_v0":
            workout_features = {
                feature.horse_id: feature
                for feature in self._workout_repository.list_saved_features_by_race(
                    race_id=race_id,
                    feature_version=WORKOUT_FEATURE_VERSION,
                )
            }

        marked_horses = [
            self._build_marked_horse(agent_id, prediction, workout_features.get(prediction["horse_id"]))
            for prediction in predictions
            if prediction["mark"] in VISIBLE_MARKS
        ]

        return ArticleInput(
            prediction_run_id=prediction_run_id,
            agent_id=agent_id,
            race=ArticleRaceInput(
                race_id=race["race_id"],
                date=race["date"],
                course_name=race["course"],
                race_number=race["race_number"],
                race_name=race["race_name"],
                surface=race["surface"],
                distance=race["distance"],
                track_condition=race["track_condition"],
            ),
            marked_horses=marked_horses,
            article_context=self._build_context(predictions, marked_horses),
            bet_suggestions=self._load_bet_suggestions(
                prediction_run_id=prediction_run_id,
                race_id=race_id,
                agent_id=agent_id,
                predictions=predictions,
            ),
        )

    @staticmethod
    def _build_marked_horse(
        agent_id: str,
        prediction: dict[str, object],
        workout_feature: object | None,
    ) -> ArticleMarkedHorse:
        commentary = build_agent_commentary(agent_id, prediction)
        return ArticleMarkedHorse(
            mark=prediction["mark"],
            horse_id=prediction["horse_id"],
            horse_name=prediction["horse_name"],
            popularity=prediction["popularity"],
            win_odds=prediction["win_odds"],
            strength_score=prediction["strength_score"],
            strength_rank=prediction["strength_rank"],
            value_score=prediction["value_score"],
            value_rank=prediction["value_rank"],
            confidence=prediction["confidence"],
            evaluation_summary=prediction["evaluation_summary"],
            positive_reasons=prediction["positive_reasons"],
            negative_reasons=prediction["negative_reasons"],
            workout_feature_confidence=(
                None if workout_feature is None else workout_feature.workout_feature_confidence
            ),
            workout_comment=None if workout_feature is None else workout_feature.workout_comment,
            workout_supplement=build_workout_supplement(workout_feature),
            agent_components=prediction.get("agent_components"),
            supervisor_comment=build_supervisor_comment(prediction),
            agent_commentary=commentary.get("agent_commentary"),
            score_breakdown=commentary.get("score_breakdown"),
            evaluation_points=commentary.get("evaluation_points"),
            negative_points=commentary.get("negative_points"),
        )

    def _build_context(
        self,
        predictions: list[dict[str, object]],
        marked_horses: list[ArticleMarkedHorse],
    ) -> ArticleContext:
        has_honmei = any(horse.mark == HONMEI_MARK for horse in marked_horses)
        has_value_pick = any(horse.mark in VALUE_MARKS for horse in marked_horses)

        runner_count = len(predictions)
        new_horse_count = sum(1 for prediction in predictions if (prediction.get("recent_n_runs") or 0) == 0)
        new_horse_heavy_race = runner_count > 0 and (new_horse_count / runner_count) >= 0.5

        marked_confidences = [
            float(prediction["confidence"])
            for prediction in predictions
            if prediction.get("mark") in VISIBLE_MARKS and prediction.get("confidence") is not None
        ]
        low_confidence_race = (not marked_confidences) or (sum(marked_confidences) / len(marked_confidences) < 0.5)

        return ArticleContext(
            has_honmei=has_honmei,
            has_value_pick=has_value_pick,
            low_confidence_race=low_confidence_race,
            new_horse_heavy_race=new_horse_heavy_race,
            recommended_summary=self._build_recommended_summary(marked_horses),
            caution_summary=self._build_caution_summary(
                has_honmei=has_honmei,
                low_confidence_race=low_confidence_race,
                new_horse_heavy_race=new_horse_heavy_race,
            ),
        )

    def _load_bet_suggestions(
        self,
        *,
        prediction_run_id: str,
        race_id: str,
        agent_id: str,
        predictions: list[dict[str, object]],
    ) -> list[ArticleBetSuggestion]:
        horse_name_by_no = {
            int(prediction["horse_no"]): str(prediction["horse_name"])
            for prediction in predictions
            if prediction.get("horse_no") is not None and prediction.get("horse_name") is not None
        }
        with sqlite_connection(self._db_path) as connection:
            ensure_bet_suggestion_schema(connection)
            rows = connection.execute(
                """
                SELECT bet_type, selection_key, stake_unit, confidence, reason,
                       odds_reference_status, odds_captured_at, odds, odds_min, odds_max,
                       expected_return_note
                  FROM bet_suggestions
                 WHERE prediction_run_id = ?
                   AND race_id = ?
                   AND agent_id = ?
                 ORDER BY
                   CASE bet_type
                     WHEN 'WIDE' THEN 1
                     WHEN 'QUINELLA' THEN 2
                     WHEN 'TRIO' THEN 3
                     ELSE 9
                   END,
                   selection_key
                """,
                [prediction_run_id, race_id, agent_id],
            ).fetchall()

        suggestions: list[ArticleBetSuggestion] = []
        for row in rows:
            horse_names = []
            for token in str(row["selection_key"]).split("|"):
                try:
                    horse_no = int(token)
                except ValueError:
                    continue
                horse_names.append(horse_name_by_no.get(horse_no, token))
            suggestions.append(
                ArticleBetSuggestion(
                    bet_type=row["bet_type"],
                    selection_key=row["selection_key"],
                    horse_names=horse_names,
                    stake_unit=row["stake_unit"],
                    confidence=row["confidence"],
                    reason=row["reason"],
                    odds_reference_status=row["odds_reference_status"],
                    odds_captured_at=row["odds_captured_at"],
                    odds=row["odds"],
                    odds_min=row["odds_min"],
                    odds_max=row["odds_max"],
                    expected_return_note=row["expected_return_note"],
                )
            )
        return suggestions


    @staticmethod
    def _build_recommended_summary(marked_horses: list[ArticleMarkedHorse]) -> str:
        if not marked_horses:
            return "明確な印対象はありません。"

        top_marks: list[str] = []
        for mark in VISIBLE_MARKS:
            for horse in marked_horses:
                if horse.mark == mark:
                    top_marks.append(f"{horse.mark}{horse.horse_name}")
                    break

        if not top_marks:
            return "明確な印対象はありません。"
        return "注目馬: " + " / ".join(top_marks)

    @staticmethod
    def _build_caution_summary(
        *,
        has_honmei: bool,
        low_confidence_race: bool,
        new_horse_heavy_race: bool,
    ) -> str:
        cautions: list[str] = []
        if not has_honmei:
            cautions.append("◎不在")
        if low_confidence_race:
            cautions.append("全体の信頼度は低め")
        if new_horse_heavy_race:
            cautions.append("過去走が少ない馬が多い")
        if not cautions:
            return ""
        return "注意点: " + " / ".join(cautions)
