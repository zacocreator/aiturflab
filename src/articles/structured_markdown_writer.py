from __future__ import annotations

from typing import Any


def render_structured_article_markdown(payload: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append(str(payload.get("title") or f"{payload['race_date']} {payload['racecourse']}{payload['race_number']}R {payload['race_name']} 予想"))
    lines.append("")
    lines.append("## 1. レース基本情報")
    if payload.get("predictor_name"):
        lines.append(f"- 予想担当: {payload['predictor_name']}")
    if payload.get("grade_badge"):
        lines.append(f"- グレード表示: {payload['grade_badge']}")
    if payload.get("race_meta"):
        lines.append(f"- レース条件: {payload['race_meta']}")
    lines.append(f"- 開催日: {payload['race_date']}")
    lines.append(f"- 競馬場: {payload['racecourse']}")
    lines.append(f"- レース番号: {payload['race_number']}R")
    lines.append(f"- レース名: {payload['race_name']}")
    lines.append(f"- 発走時刻: {payload['start_time'] or '未取得'}")
    lines.append(f"- 条件: {payload['surface']} {payload['distance']}m")
    lines.append(f"- 馬場状態: {payload['track_condition']}")
    lines.append(f"- 出走頭数: {payload['field_size']}頭")
    lines.append("")
    lines.append("## 2. このレースの見どころ")
    lines.append(_normalized_race_highlight(payload))
    lines.append("")
    lines.append("## 3. 最終予想印")
    if payload["marks"]:
        for mark in payload["marks"]:
            lines.append(f"- {mark['mark']} {mark['horse_number']}番 {mark['horse_name']}")
    else:
        lines.append("- 明確な印はありません。")
    lines.append("")
    lines.append("## 4. 予想の結論")
    lines.append(payload["summary"])
    lines.append("")
    lines.append("## 5. 印を付けた馬の根拠")
    if payload["marks"]:
        for mark in payload["marks"]:
            lines.append(f"### {mark['mark']} {mark['horse_number']}番 {mark['horse_name']}")
            lines.append(mark["reason"])
            lines.append("")
    else:
        lines.append("印対象がないため、個別根拠はありません。")
        lines.append("")
    lines.append("## 6. 買い目")
    if payload["is_pass"]:
        lines.append(f"見送り候補: {payload['pass_reason']}")
    elif payload["bets"]:
        for bet in payload["bets"]:
            selections = " - ".join(
                f"{selection['horse_number']}番 {selection['horse_name']}" for selection in bet["selections"]
            )
            lines.append(f"- {bet['bet_type']}: {selections} / {bet['amount']:,}円")
            if bet.get("reason"):
                lines.append(f"  - 理由: {bet['reason']}")
        lines.append(f"- 合計購入金額: {payload['total_bet_amount']:,}円")
    else:
        lines.append("買い目案はありません。")
    lines.append("")
    lines.append("## 7. 自信度")
    confidence = payload["confidence"]
    lines.append(f"- {confidence['score']} / 100: {confidence['grade']}")
    lines.append(f"- 理由: {confidence['reason']}")
    return "\n".join(lines).strip() + "\n"


def _normalized_race_highlight(payload: dict[str, Any]) -> str:
    text = " ".join(str(payload.get("race_highlight") or "").split())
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
    return f"{payload['racecourse']}{payload['race_number']}R {payload['race_name']}は、条件適性と展開の見立てが焦点です。"
