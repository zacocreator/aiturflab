from __future__ import annotations

from pathlib import Path
from typing import Any

from src.articles.quick_review_input_builder import QuickReviewInputBuilder


class QuickReviewTemplateWriter:
    def __init__(self, db_path: str | Path) -> None:
        self._builder = QuickReviewInputBuilder(db_path)

    def build_article_input(self, quick_validation_run_id: str) -> dict[str, Any]:
        return self._builder.build(quick_validation_run_id)

    def write_article(self, quick_validation_run_id: str) -> str:
        return self.render(self.build_article_input(quick_validation_run_id))

    def render(self, article_input: dict[str, Any]) -> str:
        race = article_input["race"]
        summary = article_input["result_summary"]
        marked = article_input["marked_predictions"]
        context = article_input["article_context"]
        top_finishers = article_input["top_finishers"]
        payouts = article_input["payouts"]

        lines: list[str] = [
            f"# {race['date']} {race['course_name']} {race['race_number']}R {race['race_name']} 速報振り返り",
            "",
            f"{format_surface(race.get('surface'))} {race['distance']}m / 馬場 {format_track_condition(race.get('track_condition'))}",
            "",
            "## 速報判定",
            self._build_lead(summary, context),
            "",
            "## 予想印と速報結果",
            *self._build_mark_lines(marked),
            "",
            "## レース上位",
            *self._build_top_finisher_lines(top_finishers),
        ]

        payout_lines = self._build_payout_lines(payouts)
        if payout_lines:
            lines.extend(["", "## 速報払戻", *payout_lines])

        lines.extend(
            [
                "",
                "## ひとこと",
                self._build_commentary(summary, marked, context),
                "",
                "※この振り返りはJRA-VAN速報系データをもとにした暫定判定です。正式な検証は、後日Core DBの正式結果更新後に行います。",
            ]
        )
        return "\n".join(lines).strip()

    @staticmethod
    def _build_lead(summary: dict[str, Any], context: dict[str, Any]) -> str:
        tone = context["review_tone"]
        if tone == "hit_win":
            return "本命が1着。速報段階では、予想の中心が結果につながったレースです。"
        if tone == "hit_place":
            finish = context.get("honmei_finish_position")
            return f"本命は{finish}着で3着以内。勝ち切りまでは届きませんでしたが、軸としては機能しました。"
        if tone == "top_pick_no_finish":
            top3 = summary.get("marked_horses_in_top3", 0)
            if top3:
                return f"本命は速報上で着順なし。印を打った馬からは{top3}頭が3着以内に入りました。"
            return "本命は速報上で着順なし。まずは正式結果で状態を確認したいレースです。"
        if tone == "partial_hit":
            top3 = summary.get("marked_horses_in_top3", 0)
            return f"本命は届きませんでしたが、印内から{top3}頭が3着以内に入りました。"
        return "印上位は馬券圏内に届かず。速報段階では見直しが必要な結果です。"

    @staticmethod
    def _build_mark_lines(marked: list[dict[str, Any]]) -> list[str]:
        if not marked:
            return ["- 印付きの馬がありません。"]
        lines: list[str] = []
        for row in marked:
            finish = format_finish(row.get("finish_position"))
            odds = format_optional_float(row.get("win_odds"))
            popularity = format_optional_int(row.get("popularity"))
            score = format_optional_float(row.get("strength_score"))
            value = format_optional_float(row.get("value_score"))
            lines.append(
                f"- {row['mark']} {row['horse_name']}: 速報{finish} / 人気 {popularity} / 単勝 {odds} / strength {score} / value {value}"
            )
        return lines

    @staticmethod
    def _build_top_finisher_lines(top_finishers: list[dict[str, Any]]) -> list[str]:
        if not top_finishers:
            return ["- 速報結果がありません。"]
        lines: list[str] = []
        for row in top_finishers:
            lines.append(
                f"- {format_finish(row.get('finish_position'))}: {row.get('horse_name')} "
                f"(馬番 {row.get('horse_no')}, 人気 {format_optional_int(row.get('popularity'))}, 単勝 {format_optional_float(row.get('win_odds'))})"
            )
        return lines

    @staticmethod
    def _build_payout_lines(payouts: list[dict[str, Any]]) -> list[str]:
        if not payouts:
            return []
        priority = {"WIN": 1, "PLACE": 2, "QUINELLA": 3, "EXACTA": 4, "TRIO": 5, "TRIFECTA": 6}
        rows = sorted(payouts, key=lambda row: (priority.get(str(row["bet_type"]), 99), str(row["selection_key"])))
        return [
            f"- {row['bet_type']} {row['selection_key']}: {format_yen(row.get('payout'))}"
            for row in rows
        ]

    @staticmethod
    def _build_commentary(
        summary: dict[str, Any],
        marked: list[dict[str, Any]],
        context: dict[str, Any],
    ) -> str:
        tone = context["review_tone"]
        honmei = next((row for row in marked if row["mark_name"] == "honmei"), None)
        if tone == "hit_win":
            return "本命評価は素直に噛み合いました。次は相手候補と買い方の精度を確認したいところです。"
        if tone == "hit_place":
            return "軸としては悪くない結果です。勝ち馬との差を、展開・条件・血統など別Agentの視点で確認すると改善材料になります。"
        if tone == "top_pick_no_finish":
            horse_name = "" if honmei is None else f"{honmei['horse_name']}は"
            return f"{horse_name}速報上では着順なしでした。取消・除外などの可能性もあるため、正式結果で再確認します。"
        if summary.get("marked_horses_in_top3", 0) > 0:
            return "本命は外しましたが、印内に好走馬はいました。印順と評価軸の重み付けを見直す材料になります。"
        return "今回は印全体が結果に結びつきませんでした。人気・展開・条件変化を含めて、正式検証で原因を確認します。"


def format_finish(value: object) -> str:
    if value is None:
        return "着順なし"
    return f"{value}着"


def format_optional_int(value: object) -> str:
    if value is None:
        return "-"
    try:
        return str(int(value))
    except (TypeError, ValueError):
        return str(value)


def format_optional_float(value: object) -> str:
    if value is None:
        return "-"
    try:
        return f"{float(value):.1f}"
    except (TypeError, ValueError):
        return str(value)


def format_yen(value: object) -> str:
    if value is None:
        return "-"
    try:
        return f"{int(value):,}円"
    except (TypeError, ValueError):
        return str(value)


def format_surface(value: object) -> str:
    text = "" if value is None else str(value)
    if text.startswith("1"):
        return "芝"
    if text.startswith("2"):
        return "ダート"
    if text.startswith("3"):
        return "障害"
    return text or "-"


def format_track_condition(value: object) -> str:
    text = "" if value is None else str(value)
    return {
        "0": "未設定",
        "1": "良",
        "2": "稍重",
        "3": "重",
        "4": "不良",
    }.get(text, text or "-")
