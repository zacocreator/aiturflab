from __future__ import annotations

from src.features.workout.repository import SavedWorkoutFeature


def build_workout_supplement(feature: SavedWorkoutFeature | None) -> str | None:
    if feature is None:
        return None
    if feature.workout_feature_confidence < 0.4:
        return None
    if feature.workout_count_30d <= 0:
        return None

    parts: list[str] = []
    if feature.latest_course_type and feature.latest_distance and feature.latest_time is not None:
        parts.append(f"調教は直近{feature.latest_course_type}{feature.latest_distance}Fで{feature.latest_time:.1f}秒。")
    elif feature.latest_workout_date:
        parts.append(f"調教は{feature.latest_workout_date}に実施。")

    if feature.latest_last_1f is not None:
        if feature.latest_last_1f <= 12.5:
            parts.append("終いの反応は軽め。")
        elif feature.latest_last_1f <= 13.5:
            parts.append("終いは標準圏。")
        else:
            parts.append("終いは強調しすぎない方がよい。")
    elif feature.days_since_latest_workout is not None and feature.days_since_latest_workout <= 7:
        parts.append("1週以内に時計を出している。")

    if not parts:
        return None
    return " ".join(parts[:2])
