from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

from src.articles.ollama_writer import format_course_name, format_surface, format_track_condition
from src.common.sqlite_connection import sqlite_connection


MARK_ORDER = {"\u25ce": 0, "\u25cb": 1, "\u25b2": 2, "\u25b3": 3, "\u2606": 4}
MARK_NAMES = {"\u25ce": "本命", "\u25cb": "対抗", "\u25b2": "単穴", "\u25b3": "連下", "\u2606": "穴"}
BET_TYPE_NAMES = {
    "WIN": "単勝",
    "PLACE": "複勝",
    "WIDE": "ワイド",
    "QUINELLA": "馬連",
    "TRIO": "三連複",
}


@dataclass(frozen=True)
class StructuredArticleBuildOptions:
    max_budget_yen: int = 10000


class StructuredArticleBuilder:
    def __init__(self, db_path: str | Path, options: StructuredArticleBuildOptions | None = None) -> None:
        self._db_path = db_path
        self._options = options or StructuredArticleBuildOptions()

    def build(self, prediction_run_id: str, race_id: str, agent_id: str) -> dict[str, Any]:
        race = self._load_race(race_id)
        predictions = self._load_predictions(prediction_run_id, race_id, agent_id)
        if not predictions:
            raise ValueError(
                f"Prediction rows not found: prediction_run_id={prediction_run_id}, race_id={race_id}, agent_id={agent_id}"
            )
        marked = [row for row in predictions if row["mark"] in MARK_ORDER]
        marked.sort(key=lambda row: (MARK_ORDER.get(row["mark"], 9), row["predicted_rank"] or 999, row["horse_number"] or 999))
        bets = self._build_bets(prediction_run_id, race_id, agent_id, marked)
        confidence = self._build_confidence(marked, bets)
        race_highlight = self._build_race_highlight(race, predictions, marked)
        summary = self._build_summary(race, marked, confidence)
        is_pass = confidence["score"] < 40 or not bets
        pass_reason = "" if not is_pass else self._build_pass_reason(confidence, bets)
        article_meta = self._build_article_metadata(agent_id, predictions)
        display_race_name = _display_race_name(race)

        return {
            "race_id": race["race_id"],
            "race_date": race["date"],
            "race_date_iso": race["date"],
            "racecourse": format_course_name(race["course_name"]),
            "race_number": race["race_no"],
            "race_name": display_race_name,
            "title": display_race_name,
            "predictor_name": _display_predictor_name(article_meta, agent_id),
            "grade_badge": _grade_badge(race.get("class_name")),
            "race_meta": _race_meta(race),
            "start_time": race["post_time"] or "",
            "surface": format_surface(race["surface"]),
            "distance": race["distance"],
            "track_condition": format_track_condition(race["track_condition"]),
            "field_size": race["field_size"] or len(predictions),
            "race_highlight": race_highlight,
            "confidence": {
                "score": confidence["score"],
                "grade": confidence["grade"],
                "reason": confidence["reason"],
            },
            "confidence_level": _confidence_level(confidence["score"]),
            "confidence_percent": confidence["score"],
            "marks": [self._build_mark_payload(row) for row in marked],
            "summary": summary,
            "bets": [] if is_pass else bets,
            "total_bet_amount": 0 if is_pass else sum(int(bet["amount"]) for bet in bets),
            "is_pass": is_pass,
            "pass_reason": pass_reason,
            "entries_data": self._build_entries_data(race, predictions),
            "featured_image_prompt": self._build_featured_image_prompt(race, article_meta),
            "generation_context": self._build_generation_context(race, article_meta, confidence),
            "metadata": {
                "prediction_run_id": prediction_run_id,
                "agent_id": agent_id,
                **article_meta,
                "max_budget_yen": self._options.max_budget_yen,
                "odds_note": "オッズは取得時点の参考値です。記事公開後の直前オッズとは異なる可能性があります。",
            },
        }

    @staticmethod
    def _build_title(race: dict[str, Any]) -> str:
        return f"{race['date']} {format_course_name(race['course_name'])}{race['race_no']}R {_display_race_name(race)} 予想"

    @staticmethod
    def _build_featured_image_prompt(race: dict[str, Any], article_meta: dict[str, Any]) -> str:
        predictor = article_meta.get("character_name") or "AI予想キャラクター"
        return (
            f"{predictor}による{format_course_name(race['course_name'])}{race['race_no']}R "
            f"{_display_race_name(race)}予想記事向けの競馬場ビジュアル"
        )

    @staticmethod
    def _build_generation_context(
        race: dict[str, Any],
        article_meta: dict[str, Any],
        confidence: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "race_name": f"{_display_race_name(race)} {str(race['date'])[:4]}",
            "predictor_name": article_meta.get("character_name") or article_meta.get("character_key") or "AI予想担当",
            "grade": _grade_badge(race.get("class_name")),
            "race_meta": _race_meta(race),
            "race_date_iso": race["date"],
            "target_reader": "週末にレース予想を読みたい競馬ファン",
            "goal": "本命・対抗・穴馬の根拠を簡潔に理解できるようにする",
            "angle": _article_angle(article_meta),
            "tone": _article_tone(article_meta),
            "confidence_level": _confidence_level(confidence.get("score") or 0),
            "confidence_percent": int(confidence.get("score") or 0),
            "must_include": [
                "本命の根拠",
                "対抗の評価理由",
                "穴馬または相手候補の評価",
                "馬場や展開への言及",
            ],
            "avoid": [
                "断定的な的中保証",
                "過度な煽り表現",
                "入力データにない事実",
            ],
            "status": "draft",
        }

    @staticmethod
    def _build_article_metadata(agent_id: str, predictions: list[dict[str, Any]]) -> dict[str, str]:
        character_key = ""
        character_name = ""
        agent_layer = ""
        character_profile: dict[str, Any] = {}
        for prediction in predictions:
            metadata = prediction.get("metadata")
            if not isinstance(metadata, dict):
                continue
            character_key = str(metadata.get("character_key") or character_key)
            character_name = str(metadata.get("character_name") or character_name)
            agent_layer = str(metadata.get("agent_layer") or agent_layer)
            if not character_profile and isinstance(metadata.get("character_profile"), dict):
                character_profile = dict(metadata["character_profile"])
            if character_key and agent_layer:
                break
        if not character_key:
            character_key = agent_id.replace("_agent_v0", "")
        article_type = "supervisor_prediction" if "supervisor" in agent_id else "character_prediction"
        return {
            "article_type": article_type,
            "character_key": character_key,
            "character_name": character_name,
            "character_profile": character_profile,
            "agent_layer": agent_layer,
        }

    def _load_race(self, race_id: str) -> dict[str, Any]:
        with sqlite_connection(self._db_path) as connection:
            row = connection.execute(
                """
                SELECT race_id, date, course_name, race_no, race_name, post_time,
                       surface, distance, track_condition,
                       CASE
                         WHEN COALESCE(field_size, 0) < COALESCE((
                           SELECT COUNT(*)
                             FROM racecard_entries
                            WHERE race_id = races.race_id
                         ), 0)
                         THEN (
                           SELECT COUNT(*)
                             FROM racecard_entries
                            WHERE race_id = races.race_id
                         )
                         ELSE field_size
                       END AS field_size,
                       class_name
                  FROM races
                 WHERE race_id = ?
                """,
                [race_id],
            ).fetchone()
        if row is None:
            raise ValueError(f"Race not found: {race_id}")
        return dict(row)

    def _load_predictions(self, prediction_run_id: str, race_id: str, agent_id: str) -> list[dict[str, Any]]:
        with sqlite_connection(self._db_path) as connection:
            rows = connection.execute(
                """
                SELECT ap.mark, ap.predicted_rank, ap.evaluation_summary, ap.positive_reasons,
                       ap.negative_reasons, ap.confidence, ap.metadata_json,
                       s.raw_score, s.normalized_score, s.rank AS score_rank,
                       NULLIF(e.horse_no, 0) AS entry_horse_no,
                       rc.horse_no AS racecard_horse_no,
                       COALESCE(h.horse_name, rc.horse_name, ap.horse_id) AS horse_name,
                       ap.horse_id,
                       COALESCE(e.jockey_name, rc.jockey_name) AS jockey_name,
                       COALESCE(e.trainer_name, rc.trainer_name) AS trainer_name,
                       COALESCE(e.frame_no, rc.frame_no) AS frame_no,
                       COALESCE(e.carried_weight, rc.carried_weight) AS carried_weight,
                       COALESCE(e.running_style_code, rc.running_style_code) AS running_style_code,
                       r.popularity,
                       r.win_odds
                  FROM agent_predictions ap
                  JOIN agent_scores s
                    ON s.prediction_run_id = ap.prediction_run_id
                   AND s.race_id = ap.race_id
                   AND s.horse_id = ap.horse_id
                   AND s.agent_id = ap.agent_id
                  LEFT JOIN entries e
                    ON e.race_id = ap.race_id
                   AND e.horse_id = ap.horse_id
                  LEFT JOIN racecard_entries rc
                    ON rc.race_id = ap.race_id
                   AND rc.horse_id = ap.horse_id
                   AND rc.snapshot_id = (
                     SELECT snapshot_id
                       FROM racecard_snapshots
                      WHERE race_id = ap.race_id
                      ORDER BY captured_at DESC
                      LIMIT 1
                   )
                  LEFT JOIN horses h
                    ON h.horse_id = ap.horse_id
                  LEFT JOIN results r
                    ON r.race_id = ap.race_id
                   AND r.horse_id = ap.horse_id
                 WHERE ap.prediction_run_id = ?
                   AND ap.race_id = ?
                   AND ap.agent_id = ?
                 ORDER BY COALESCE(e.horse_no, rc.horse_no, 999)
                """,
                [prediction_run_id, race_id, agent_id],
            ).fetchall()
        return [self._map_prediction(row) for row in rows]

    @staticmethod
    def _map_prediction(row: Any) -> dict[str, Any]:
        metadata = _parse_json(row["metadata_json"])
        horse_number = _to_int(row["entry_horse_no"], row["racecard_horse_no"])
        return {
            "mark": row["mark"],
            "horse_number": horse_number,
            "horse_id": row["horse_id"],
            "horse_name": row["horse_name"],
            "predicted_rank": _to_int(row["predicted_rank"], row["score_rank"], metadata.get("strength_rank")),
            "score": _to_float(metadata.get("strength_score"), row["raw_score"], row["normalized_score"]),
            "normalized_score": _to_float(metadata.get("normalized_score"), row["normalized_score"], row["raw_score"]),
            "confidence": _to_float(row["confidence"]),
            "evaluation_summary": row["evaluation_summary"],
            "positive_reasons": _parse_reason_list(row["positive_reasons"]),
            "negative_reasons": _parse_reason_list(row["negative_reasons"]),
            "metadata": metadata,
            "popularity": _to_int(row["popularity"], metadata.get("popularity_rank")),
            "win_odds": _to_float(row["win_odds"], metadata.get("win_odds")),
            "jockey_name": row["jockey_name"],
            "trainer_name": row["trainer_name"],
            "frame_no": _to_int(row["frame_no"]),
            "running_style_code": row["running_style_code"],
            "carried_weight": _to_float(row["carried_weight"]),
        }

    def _build_entries_data(self, race: dict[str, Any], predictions: list[dict[str, Any]]) -> list[dict[str, Any]]:
        racecard_rows = self._load_racecard_entries(race["race_id"])
        prediction_by_horse_id = {row["horse_id"]: row for row in predictions}
        past_runs_by_horse_id = self._load_recent_past_runs(
            horse_ids=[row["horse_id"] for row in racecard_rows],
            target_date=str(race["date"]),
        )

        rows = racecard_rows or predictions
        result = []
        for row in rows:
            prediction = prediction_by_horse_id.get(row["horse_id"], {})
            merged = {
                **row,
                **prediction,
                "horse_number": prediction.get("horse_number") or row.get("horse_number"),
                "frame_no": prediction.get("frame_no") or row.get("frame_no"),
                "horse_name": prediction.get("horse_name") or row.get("horse_name"),
                "jockey_name": prediction.get("jockey_name") or row.get("jockey_name"),
                "trainer_name": prediction.get("trainer_name") or row.get("trainer_name"),
                "carried_weight": prediction.get("carried_weight") or row.get("carried_weight"),
                "running_style_code": prediction.get("running_style_code") or row.get("running_style_code"),
                "past_performances": past_runs_by_horse_id.get(row["horse_id"], []),
            }
            result.append(_entry_data_payload(merged))

        return sorted(result, key=lambda item: item["num"] or 999)

    def _load_racecard_entries(self, race_id: str) -> list[dict[str, Any]]:
        with sqlite_connection(self._db_path) as connection:
            rows = connection.execute(
                """
                SELECT
                  rc.horse_id,
                  rc.horse_no AS horse_number,
                  rc.frame_no,
                  rc.horse_name,
                  rc.jockey_name,
                  rc.trainer_name,
                  rc.carried_weight,
                  rc.running_style_code
                FROM racecard_entries rc
                WHERE rc.race_id = ?
                  AND rc.snapshot_id = (
                    SELECT snapshot_id
                      FROM racecard_snapshots
                     WHERE race_id = rc.race_id
                     ORDER BY captured_at DESC
                     LIMIT 1
                  )
                ORDER BY rc.horse_no
                """,
                [race_id],
            ).fetchall()
        return [dict(row) for row in rows]

    def _load_recent_past_runs(self, horse_ids: list[str], target_date: str) -> dict[str, list[dict[str, Any]]]:
        if not horse_ids:
            return {}

        result: dict[str, list[dict[str, Any]]] = {}
        with sqlite_connection(self._db_path) as connection:
            for horse_id in horse_ids:
                rows = connection.execute(
                    """
                    SELECT
                      s.horse_id,
                      r.date AS race_date,
                      r.course_name,
                      r.surface,
                      r.distance,
                      r.track_condition,
                      r.class_name,
                      rr.finish_position,
                      rr.margin,
                      s.time_index_score
                    FROM result_time_index_scores s
                    INNER JOIN races r
                      ON r.race_id = s.race_id
                    LEFT JOIN results rr
                      ON rr.race_id = s.race_id
                     AND rr.horse_id = s.horse_id
                    WHERE s.horse_id = ?
                      AND r.date < ?
                      AND s.time_index_score IS NOT NULL
                      AND s.feature_version = (
                        SELECT t.feature_version
                          FROM result_time_index_scores t
                         WHERE t.race_id = s.race_id
                           AND t.horse_id = s.horse_id
                         ORDER BY t.computed_at DESC
                         LIMIT 1
                      )
                    ORDER BY r.date DESC, s.race_id DESC
                    LIMIT 5
                    """,
                    [horse_id, target_date],
                ).fetchall()

                result[horse_id] = [
                    {
                        "date": _short_date(row["race_date"]),
                        "rating": _short_class_name(row["class_name"]),
                        "venue": format_course_name(row["course_name"]),
                        "surface": format_surface(row["surface"]),
                        "distance": row["distance"],
                        "condition": format_track_condition(row["track_condition"]),
                        "place": _place_label(row["finish_position"]),
                        "margin": _margin_label(row["margin"]),
                        "score": _round_or_none(row["time_index_score"]),
                    }
                    for row in rows
                ]
        return result

    def _build_mark_payload(self, row: dict[str, Any]) -> dict[str, Any]:
        return {
            "mark": row["mark"],
            "horse_number": row["horse_number"] or 0,
            "horse_name": row["horse_name"],
            "score": _round_or_none(row["score"]),
            "normalized_score": _round_or_none(row["normalized_score"]),
            "confidence_percent": _round_or_none((row["confidence"] or 0.0) * 100.0),
            "reason": self._build_horse_reason(row),
            "score_breakdown": _build_score_breakdown(row["metadata"]),
        }

    def _build_horse_reason(self, row: dict[str, Any]) -> str:
        parts: list[str] = []
        character_name = str(row["metadata"].get("character_name") or "")
        if row["score"] is not None and row["predicted_rank"] is not None:
            parts.append(_character_opening_sentence(row, character_name))
        component_text = _character_component_reason(row["metadata"])
        if component_text:
            parts.append(component_text)
        if row["positive_reasons"]:
            reason_items = _format_reason_items(row["positive_reasons"][:2])
            if reason_items:
                parts.append("特に評価を支えているのは、" + "、".join(reason_items) + "です")
        components = row["metadata"].get("components")
        if isinstance(components, dict):
            component_text = _component_reason(components)
            if component_text:
                parts.append(component_text)
        if row["negative_reasons"]:
            reason_items = _format_reason_items(row["negative_reasons"][:1])
            if reason_items:
                parts.append("ただし確認点は、" + "、".join(reason_items) + "です")
        if not parts:
            parts.append(row["evaluation_summary"] or "保存済み予想では印対象として評価されています")
        return "。".join(part.rstrip("。") for part in parts if part) + "。"

    def _build_race_highlight(
        self,
        race: dict[str, Any],
        predictions: list[dict[str, Any]],
        marked: list[dict[str, Any]],
    ) -> str:
        field_size = race["field_size"] or len(predictions)
        surface = format_surface(race["surface"])
        distance = race["distance"]
        top_scores = [row["score"] for row in marked[:3] if row["score"] is not None]
        if field_size >= 15:
            return f"{field_size}頭立ての多頭数で、{surface}{distance}mへの適性と位置取りが焦点になります。印上位だけでなく、相手候補の拾い方も重要なレースです。"
        if len(top_scores) >= 2 and max(top_scores) - min(top_scores) <= 8:
            return f"上位評価の差が大きくなく、能力比較が難しい一戦です。{surface}{distance}mの条件に合う馬をどこまで重視するかがポイントになります。"
        if marked:
            top = marked[0]
            return f"{top['horse_name']}を中心に見る構成ですが、相手候補にも評価できる馬がいます。{surface}{distance}mの条件適性と当日の馬場が予想上の焦点です。"
        return f"{surface}{distance}mの条件で、各馬の適性比較が焦点になります。明確な軸が作りにくい場合は無理に勝負しない判断も必要です。"

    def _build_race_highlight(
        self,
        race: dict[str, Any],
        predictions: list[dict[str, Any]],
        marked: list[dict[str, Any]],
    ) -> str:
        surface = format_surface(race["surface"])
        distance = race["distance"]
        field_size = race["field_size"] or len(predictions)
        if not marked:
            return f"{surface}{distance}mで行われる一戦です。出走各馬の比較材料を見極めながら入りたいレースです。"

        top = marked[0]
        top_name = str(top["horse_name"])
        rivals = [str(row["horse_name"]) for row in marked[1:4] if row.get("horse_name")]
        rival_text = "、".join(rivals[:2])
        top_score = top.get("score")
        second_score = marked[1].get("score") if len(marked) >= 2 else None
        score_gap = None
        if isinstance(top_score, (int, float)) and isinstance(second_score, (int, float)):
            score_gap = float(top_score) - float(second_score)

        suitability_text = f"{surface}{distance}mの条件適性"
        if field_size >= 15:
            return (
                f"{field_size}頭立てで、{suitability_text}と位置取りの噛み合いが鍵になります。"
                f"{top_name}を上位に取りましたが、{rival_text or '相手候補'}との比較まで見ておきたいレースです。"
            )
        if score_gap is not None and score_gap >= 12:
            return (
                f"{top_name}が評価の中心ですが、{suitability_text}をどう裏付けられるかが焦点です。"
                f"{rival_text or '相手候補'}がどこまで迫れるかを含めて見たい一戦です。"
            )
        if score_gap is not None and score_gap <= 5:
            return (
                f"上位勢の評価差が小さく、力関係の見極めが難しいレースです。"
                f"{suitability_text}と当日の馬場を踏まえて、{top_name}と{rival_text or '相手候補'}の比較がポイントになります。"
            )
        return (
            f"{top_name}を中心視していますが、相手候補にも差のない馬がいます。"
            f"{suitability_text}と当日の馬場が予想の分かれ目になりそうです。"
        )

    def _build_summary(
        self,
        race: dict[str, Any],
        marked: list[dict[str, Any]],
        confidence: dict[str, Any],
    ) -> str:
        if not marked:
            return "明確な中心馬は置かず、レース全体を慎重に見たい予想です。"
        honmei = _first_mark(marked, "\u25ce") or marked[0]
        partners = [row["horse_name"] for row in marked[1:4]]
        partner_text = "、".join(partners) if partners else "相手候補"
        risk = "不安要素は、過去走や条件材料が薄い馬が含まれる点です。"
        if confidence["score"] < 60:
            risk = "最大の不安要素は、上位評価の信頼度が標準的で、決め手を絞り切りにくい点です。"
        return (
            f"結論としては{honmei['horse_name']}を中心に評価します。"
            f"総合スコアと印順から軸候補として扱いますが、展開や馬場次第で相手候補の食い込みも見ておきたいレースです。"
            f"主な相手は{partner_text}です。{risk}"
        )

    def _build_confidence(self, marked: list[dict[str, Any]], bets: list[dict[str, Any]]) -> dict[str, Any]:
        if not marked:
            return {"score": 0, "grade": "難解または見送り候補", "reason": "印対象がなく、勝負材料が不足しています。"}
        top_conf = marked[0]["confidence"] or 0.0
        avg_conf = sum((row["confidence"] or 0.0) for row in marked) / len(marked)
        score_gap = 0.0
        if len(marked) >= 2 and marked[0]["score"] is not None and marked[1]["score"] is not None:
            score_gap = max(0.0, marked[0]["score"] - marked[1]["score"])
        score = round(max(0.0, min(100.0, top_conf * 70 + avg_conf * 20 + min(score_gap, 10.0))))
        if score >= 80:
            grade = "強く勝負したい"
        elif score >= 60:
            grade = "有力"
        elif score >= 40:
            grade = "標準"
        else:
            grade = "難解または見送り候補"
        top_label = "本命候補" if marked[0]["mark"] == "\u25ce" else "中心候補"
        bet_note = "買い目案も作成できます" if bets else "買い目案は控えめです"
        return {
            "score": int(score),
            "grade": grade,
            "reason": f"{top_label}の評価材料の厚さと、印全体の安定感をもとに判定しました。{bet_note}。",
        }

    def _build_bets(self, prediction_run_id: str, race_id: str, agent_id: str, marked: list[dict[str, Any]]) -> list[dict[str, Any]]:
        suggestions = self._load_bet_suggestions(prediction_run_id, race_id, agent_id)
        honmei = _first_mark(marked, "\u25ce")
        bets: list[dict[str, Any]] = []
        for suggestion in suggestions:
            horses = _horses_for_selection(marked, suggestion["selection_key"])
            if horses:
                bets.append(
                    {
                        "bet_type": BET_TYPE_NAMES.get(suggestion["bet_type"], suggestion["bet_type"]),
                        "selections": [_selection_payload(row) for row in horses],
                        "amount": 0,
                        "reason": suggestion["reason"] or "予想印から作成した買い目案です。",
                        "odds_reference": suggestion["expected_return_note"] or "",
                    }
                )
        if bets:
            return self._allocate_bet_amounts(bets, marked)
        if honmei is not None:
            bets.append(_bet_payload("WIN", [honmei], 0, "本命馬を単勝で押さえる買い目。"))
            bets.append(_bet_payload("PLACE", [honmei], 0, "本命馬の複勝でリスクを抑える買い目。"))
        bets.extend(_fallback_combination_bets(marked))
        return self._allocate_bet_amounts(bets, marked)

    def _load_bet_suggestions(self, prediction_run_id: str, race_id: str, agent_id: str) -> list[dict[str, Any]]:
        with sqlite_connection(self._db_path) as connection:
            rows = connection.execute(
                """
                SELECT bet_type, selection_key, reason, expected_return_note, confidence
                  FROM bet_suggestions
                 WHERE prediction_run_id = ?
                   AND race_id = ?
                   AND agent_id = ?
                 ORDER BY
                   CASE bet_type WHEN 'WIDE' THEN 1 WHEN 'QUINELLA' THEN 2 WHEN 'TRIO' THEN 3 ELSE 9 END,
                   selection_key
                """,
                [prediction_run_id, race_id, agent_id],
            ).fetchall()
        return [dict(row) for row in rows]

    def _allocate_bet_amounts(self, bets: list[dict[str, Any]], marked: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not bets:
            return []
        confidence = self._build_confidence(marked, [])
        if confidence["score"] >= 80:
            budget = self._options.max_budget_yen
        elif confidence["score"] >= 60:
            budget = min(7000, self._options.max_budget_yen)
        elif confidence["score"] >= 40:
            budget = min(3000, self._options.max_budget_yen)
        else:
            return []

        weights = []
        for bet in bets:
            if bet["bet_type"] == "単勝":
                weights.append(1.5)
            elif bet["bet_type"] == "複勝":
                weights.append(2.0)
            elif bet["bet_type"] == "ワイド":
                weights.append(1.5)
            elif bet["bet_type"] == "馬連":
                weights.append(1.0)
            elif bet["bet_type"] == "三連複":
                weights.append(1.0)
            else:
                weights.append(1.0)
        total_weight = sum(weights)
        allocated: list[dict[str, Any]] = []
        running_total = 0
        for bet, weight in zip(bets, weights):
            amount = int(round((budget * weight / total_weight) / 100.0) * 100)
            amount = max(100, amount)
            updated = dict(bet)
            updated["amount"] = amount
            allocated.append(updated)
            running_total += amount
        diff = budget - running_total
        if allocated and diff != 0:
            allocated[0]["amount"] = max(100, allocated[0]["amount"] + diff)
        return [bet for bet in allocated if bet["amount"] > 0]

    @staticmethod
    def _build_pass_reason(confidence: dict[str, Any], bets: list[dict[str, Any]]) -> str:
        if not bets:
            return "買い目案を作るだけの印・根拠が不足しているため見送り候補です。"
        return f"自信度が{confidence['grade']}のため、無理に予算を使い切らない判断です。"


def _bet_payload(bet_type: str, horses: list[dict[str, Any]], amount: int, reason: str) -> dict[str, Any]:
    return {
        "bet_type": BET_TYPE_NAMES.get(bet_type, bet_type),
        "selections": [_selection_payload(row) for row in horses],
        "amount": amount,
        "reason": reason,
    }


def _selection_payload(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "horse_number": row["horse_number"] or 0,
        "horse_name": row["horse_name"],
    }


def _display_race_name(race: dict[str, Any]) -> str:
    race_name = str(race.get("race_name") or "").strip()
    if race_name and race_name.upper() != "UNKNOWN RACE":
        return race_name
    class_name = str(race.get("class_name") or "").strip()
    if class_name:
        return class_name
    return "一般"


def _display_predictor_name(article_meta: dict[str, Any], agent_id: str) -> str:
    name = str(article_meta.get("character_name") or article_meta.get("character_key") or agent_id).strip()
    # WordPress character display names are stored without a separator space.
    if name == "野原 しすう":
        return "野原しすう"
    return name


def _character_opening_sentence(row: dict[str, Any], character_name: str) -> str:
    rank = row["predicted_rank"]
    score = row["score"]
    if character_name == "野原 しすう":
        if rank == 1:
            return f"指数重視で入るなら、この馬をまず中心に置きます。総合評価は{score:.1f}で1位です"
        return f"相手候補としては{rank}番手。総合評価は{score:.1f}です"
    if character_name:
        return f"{character_name}としては{rank}位、スコア{score:.1f}で評価しています"
    return f"総合評価では{rank}位、スコア{score:.1f}です"


def _fallback_combination_bets(marked: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if len(marked) < 2:
        return []
    honmei = _first_mark(marked, "\u25ce") or marked[0]
    partners = [row for row in marked if row["horse_id"] != honmei["horse_id"]]
    bets: list[dict[str, Any]] = []
    if partners:
        bets.append(
            _bet_payload(
                "WIDE",
                [honmei, partners[0]],
                0,
                "本命と上位相手を組み合わせ、単複だけに寄せすぎないための押さえです。",
            )
        )
        bets.append(
            _bet_payload(
                "QUINELLA",
                [honmei, partners[0]],
                0,
                "本命から対抗格へ流す想定の馬連です。オッズ未取得のため金額は控えめに扱います。",
            )
        )
    if len(partners) >= 2:
        bets.append(
            _bet_payload(
                "TRIO",
                [honmei, partners[0], partners[1]],
                0,
                "本命を軸に、上位評価2頭を相手にした三連複の基本形です。",
            )
        )
    return bets


def _entry_data_payload(row: dict[str, Any]) -> dict[str, Any]:
    metadata = row.get("metadata") if isinstance(row.get("metadata"), dict) else {}
    breakdown = _build_score_breakdown(metadata)
    by_agent = {item["agent_id"]: item for item in breakdown}
    condition = by_agent.get("condition_agent_v0") or {}
    pedigree = by_agent.get("pedigree_agent_v0") or {}
    suitability_values = [
        value
        for value in [condition.get("score"), pedigree.get("score")]
        if isinstance(value, (int, float))
    ]
    suitability = round(sum(suitability_values) / len(suitability_values)) if suitability_values else None
    return {
        "waku": row.get("frame_no"),
        "num": row.get("horse_number") or 0,
        "symbol": row.get("mark") or "",
        "name": row.get("horse_name") or "",
        "jockey": row.get("jockey_name") or "",
        "weight": "" if row.get("carried_weight") is None else _format_number(row.get("carried_weight")),
        "odds": "" if row.get("win_odds") is None else _format_number(row.get("win_odds")),
        "score": _round_or_none(row.get("score")),
        "speed": _round_or_none((by_agent.get("index_agent_v0") or {}).get("score")),
        "stamina": None,
        "spurt": _round_or_none((by_agent.get("pace_agent_v0") or {}).get("score")),
        "suitability": suitability,
        "jockey_compat": None,
        "score_breakdown": breakdown,
        "past_performances": row.get("past_performances") or [],
    }


def _horses_for_selection(marked: list[dict[str, Any]], selection_key: str) -> list[dict[str, Any]]:
    by_no = {row["horse_number"]: row for row in marked if row["horse_number"] is not None}
    horses: list[dict[str, Any]] = []
    for token in str(selection_key).split("|"):
        number = _to_int(token)
        if number in by_no:
            horses.append(by_no[number])
    return horses


def _first_mark(marked: list[dict[str, Any]], mark: str) -> dict[str, Any] | None:
    for row in marked:
        if row["mark"] == mark:
            return row
    return None


def _component_reason(components: dict[str, Any]) -> str:
    labels = {
        "index_agent_v0": "指数",
        "pace_agent_v0": "展開",
        "condition_agent_v0": "条件",
        "pedigree_agent_v0": "血統",
        "workout_agent_v0": "調教",
    }
    good: list[str] = []
    for agent_id, label in labels.items():
        component = components.get(agent_id)
        if not isinstance(component, dict):
            continue
        rank = _to_int(component.get("rank"))
        confidence = _to_float(component.get("prediction_confidence"), component.get("confidence"))
        if rank is not None and rank <= 3 and (confidence is None or confidence >= 0.4):
            good.append(f"{label}面で上位評価")
    if not good:
        return ""
    return "、".join(good[:3]) + "も材料です"


def _build_score_breakdown(metadata: dict[str, Any]) -> list[dict[str, Any]]:
    scores = metadata.get("component_scores")
    ranks = metadata.get("component_ranks")
    confidences = metadata.get("component_confidences")
    if not isinstance(scores, dict) or not isinstance(ranks, dict):
        fallback_summary = metadata.get("input_score_summary")
        if not isinstance(fallback_summary, dict):
            return []
        labels = {
            "index_agent_v0": "指数",
            "pace_agent_v0": "展開",
            "condition_agent_v0": "条件",
            "pedigree_agent_v0": "血統",
            "workout_agent_v0": "調教",
        }
        order = ["index_agent_v0", "pace_agent_v0", "condition_agent_v0", "pedigree_agent_v0", "workout_agent_v0"]
        result = []
        for agent_id in order:
            item = fallback_summary.get(agent_id)
            if not isinstance(item, dict):
                continue
            result.append(
                {
                    "agent_id": agent_id,
                    "label": labels[agent_id],
                    "score": _to_float(item.get("normalized_score")),
                    "rank": _to_int(item.get("rank")),
                    "confidence": _to_float(item.get("confidence")),
                }
            )
        return result
    labels = {
        "index_agent_v0": "指数",
        "pace_agent_v0": "展開",
        "condition_agent_v0": "条件",
        "pedigree_agent_v0": "血統",
        "workout_agent_v0": "調教",
    }
    order = ["index_agent_v0", "pace_agent_v0", "condition_agent_v0", "pedigree_agent_v0", "workout_agent_v0"]
    result = []
    for agent_id in order:
        score = _to_float(scores.get(agent_id)) if agent_id in scores else None
        rank = _to_int(ranks.get(agent_id)) if agent_id in ranks else None
        confidence = None
        if isinstance(confidences, dict) and agent_id in confidences:
            confidence = _to_float(confidences.get(agent_id))
        result.append(
            {
                "agent_id": agent_id,
                "label": labels[agent_id],
                "score": score,
                "rank": rank,
                "confidence": confidence,
            }
        )
    return result


def _character_component_reason(metadata: dict[str, Any]) -> str:
    breakdown = _build_score_breakdown(metadata)
    if not breakdown:
        return ""

    primary_axis = str(metadata.get("primary_axis") or "")
    character_name = str(metadata.get("character_name") or "")
    axis_to_agent = {
        "index": "index_agent_v0",
        "pace": "pace_agent_v0",
        "condition": "condition_agent_v0",
        "pedigree": "pedigree_agent_v0",
        "workout": "workout_agent_v0",
    }
    primary_agent = axis_to_agent.get(primary_axis)
    primary = next((item for item in breakdown if item["agent_id"] == primary_agent), None)
    supports = [
        item for item in breakdown
        if item["agent_id"] != primary_agent
        and item["score"] is not None
        and item["rank"] is not None
        and item["rank"] <= 4
        and (item["confidence"] is None or item["confidence"] >= 0.4)
    ]
    cautions = [
        item for item in breakdown
        if item["score"] is not None
        and item["rank"] is not None
        and item["rank"] >= 8
        and (item["confidence"] is None or item["confidence"] >= 0.3)
    ]

    fragments: list[str] = []
    if primary and primary["score"] is not None and primary["rank"] is not None:
        if primary["rank"] == 1:
            fragments.append(f"まず{primary['label']}が{primary['score']:.1f}で1位。ここが評価の軸です")
        elif primary["rank"] <= 3:
            fragments.append(f"まず{primary['label']}が{primary['score']:.1f}で{primary['rank']}位と上位圏です")
        else:
            fragments.append(f"まず{primary['label']}は{primary['score']:.1f}で{primary['rank']}位。軸としては少し割り引きます")
    if supports:
        support_text = "、".join(
            f"{item['label']}も{item['score']:.1f}で{item['rank']}位"
            for item in supports[:3]
            if item["score"] is not None and item["rank"] is not None
        )
        if support_text:
            fragments.append(f"そこに{support_text}が加わります")
    if cautions:
        caution_text = "、".join(
            f"{item['label']}は{item['rank']}位"
            for item in cautions[:2]
            if item["rank"] is not None
        )
        if caution_text:
            fragments.append(f"ただ、{caution_text}なので、その点は強調しすぎません")
    if not fragments:
        return ""
    if character_name == "野原 しすう" or primary_axis == "index":
        return "数字を分解すると、" + "。".join(fragments)
    return "内訳を見ると、" + "。".join(fragments)


def _format_reason_items(items: list[str]) -> list[str]:
    return [_format_reason_item(item) for item in items if _format_reason_item(item)]


def _format_reason_item(item: str) -> str:
    text = str(item)
    agent_labels = {
        "index_agent_v0": "指数",
        "pace_agent_v0": "展開",
        "condition_agent_v0": "条件",
        "pedigree_agent_v0": "血統",
        "workout_agent_v0": "調教",
    }
    if text.startswith("rank1_agents="):
        agents = _format_agent_list(text.split("=", 1)[1], agent_labels)
        return f"{agents}で1位評価"
    if text.startswith("top3_agents="):
        agents = _format_agent_list(text.split("=", 1)[1], agent_labels)
        return f"{agents}で上位評価"
    if text.startswith("available_agent_count="):
        value = text.split("=", 1)[1]
        return f"{value}つの専門評価が利用可能"
    if text.startswith("low_supervisor_confidence="):
        return "総合的な材料の強さは高くない"
    if text.startswith("index_rank="):
        return f"指数順位が{text.split('=', 1)[1]}位"
    if text.startswith("multi_agent_agreement="):
        return "複数の見方がある程度かみ合っていること"
    if text.startswith("high_character_confidence="):
        return "評価材料が比較的そろっていること"
    if text.startswith("index_top3="):
        return f"指数で上位圏に入っていること"
    if text.startswith("few_runs_penalty="):
        return "過去走データが少なく、指数の信頼度を少し割り引く必要がある点"
    if text == "low_index_confidence":
        return "指数材料の信頼度がまだ高くない点"
    if text == "component_coverage_low":
        return "利用できる専門評価が少ない点"
    if text == "low_or_unknown_confidence":
        return "評価材料の確かさがまだ弱い点"
    if text == "unknown_rank":
        return "順位評価が不明な点"
    if text == "no_prior_time_index_runs":
        return "過去走指数の材料がない点"
    return _normalize_free_reason_item(text)


def _normalize_free_reason_item(text: str) -> str:
    text = text.strip().rstrip("。")
    if not text:
        return ""
    if text.endswith(("です", "ます")):
        return text
    if text.endswith(("している", "されている", "できている", "不足している")):
        return text + "点"
    if text.endswith("下位"):
        return text + "にある点"
    if text.endswith("4位以下"):
        return text + "にとどまる点"
    if text.endswith(("低い", "高い", "薄い", "弱い", "強い", "少ない", "多い")):
        return text + "点"
    return text


def _format_agent_list(value: str, labels: dict[str, str]) -> str:
    names = [labels.get(token.strip(), token.strip()) for token in value.split(",") if token.strip()]
    return "・".join(names) if names else "専門Agent"


def _grade_badge(class_name: Any) -> str:
    text = str(class_name or "").upper()
    if "G1" in text or "Ｇ１" in text:
        return "G1"
    if "G2" in text or "Ｇ２" in text:
        return "G2"
    if "G3" in text or "Ｇ３" in text:
        return "G3"
    if "重賞" in text or "OPEN" in text or "OP" in text:
        return "重賞"
    return "一般"


def _race_meta(race: dict[str, Any]) -> str:
    return f"{format_course_name(race['course_name'])} · {format_surface(race['surface'])} {race['distance']}m"


def _article_angle(article_meta: dict[str, Any]) -> str:
    key = str(article_meta.get("character_key") or "")
    if key == "index_character":
        return "近走指数と専門スコア内訳を重視"
    if key == "pace_character":
        return "展開と脚質面を重視"
    if key == "condition_character":
        return "コース・距離・馬場適性を重視"
    if key == "pedigree_character":
        return "血統適性を重視"
    if key == "workout_character":
        return "調教材料を重視"
    if key == "supervisor_character":
        return "各キャラクターの見解を総合"
    return "保存済み予想スコアを重視"


def _article_tone(article_meta: dict[str, Any]) -> str:
    profile = article_meta.get("character_profile")
    if isinstance(profile, dict) and profile.get("speaking_style"):
        return " / ".join(str(item) for item in profile["speaking_style"][:3])
    return "自信がありつつ煽りすぎない"


def _confidence_level(score: int | float) -> str:
    value = float(score)
    if value >= 80:
        return "高"
    if value >= 40:
        return "中"
    return "低"


def _round_or_none(value: Any) -> int | None:
    parsed = _to_float(value)
    return None if parsed is None else int(round(parsed))


def _format_number(value: Any) -> str:
    parsed = _to_float(value)
    if parsed is None:
        return ""
    if parsed.is_integer():
        return str(int(parsed))
    return f"{parsed:.1f}"


def _short_date(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    parts = text[:10].replace("/", "-").split("-")
    if len(parts) >= 3:
        month = _to_int(parts[1])
        day = _to_int(parts[2])
        if month and day:
            return f"{month}/{day}"
    return text[:10]


def _short_class_name(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    upper = text.upper()
    for label in ("G1", "G2", "G3"):
        if label in upper:
            return label
    if "OPEN" in upper or "OP" in upper:
        return "OP"
    if "L" == upper or "LISTED" in upper:
        return "L"
    return text[:4]


def _place_label(value: Any) -> str:
    place = _to_int(value)
    return "" if place is None or place <= 0 else f"{place}着"


def _margin_label(value: Any) -> str:
    margin = _to_float(value)
    if margin is None:
        return ""
    sign = "+" if margin >= 0 else ""
    return f"{sign}{margin:.1f}"


def _parse_json(value: Any) -> dict[str, Any]:
    if not value:
        return {}
    try:
        parsed = json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _parse_reason_list(value: Any) -> list[str]:
    if not value:
        return []
    if isinstance(value, list):
        return [str(item) for item in value if str(item).strip()]
    text = str(value).strip()
    if not text or text == "[]":
        return []
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return [text]
    if isinstance(parsed, list):
        return [str(item) for item in parsed if str(item).strip()]
    return [str(parsed)]


def _to_int(*values: Any) -> int | None:
    for value in values:
        if value is None:
            continue
        try:
            return int(value)
        except (TypeError, ValueError):
            continue
    return None


def _to_float(*values: Any) -> float | None:
    for value in values:
        if value is None:
            continue
        try:
            return float(value)
        except (TypeError, ValueError):
            continue
    return None
