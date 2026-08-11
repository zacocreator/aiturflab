from __future__ import annotations

import json
from pathlib import Path

from src.articles.article_input_builder import ArticleInputBuilder
from src.articles.article_input_schema import ArticleBetSuggestion, ArticleInput, ArticleMarkedHorse


HONMEI_MARK = "\u25ce"
TAIKOU_MARK = "\u25cb"
VALUE_MARK = "\u25b2"
STAR_MARK = "\u2606"
MAJOR_MARKS = {HONMEI_MARK, TAIKOU_MARK, VALUE_MARK}


class TemplateArticleWriter:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self._builder = ArticleInputBuilder(db_path)

    def build_article_input(
        self,
        prediction_run_id: str,
        race_id: str,
        agent_id: str = "index_agent_v0",
    ) -> ArticleInput:
        return self._builder.build(
            prediction_run_id=prediction_run_id,
            race_id=race_id,
            agent_id=agent_id,
        )

    def write_article(
        self,
        prediction_run_id: str,
        race_id: str,
        agent_id: str = "index_agent_v0",
    ) -> str:
        return self.render(self.build_article_input(prediction_run_id, race_id, agent_id))

    def render(self, article_input: ArticleInput) -> str:
        if article_input.agent_id == "supervisor_agent_v0":
            return self._render_supervisor_article(article_input)
        if article_input.agent_id == "pace_agent_v0":
            return self._render_pace_article(article_input)
        if article_input.agent_id == "condition_agent_v0":
            return self._render_specialist_article(
                article_input=article_input,
                title_suffix="条件適性予想",
                section_title="条件Agent印",
                view_title="条件適性見解",
                score_label="condition",
                axis_label="条件適性",
            )
        if article_input.agent_id == "pedigree_agent_v0":
            return self._render_specialist_article(
                article_input=article_input,
                title_suffix="血統予想",
                section_title="血統Agent印",
                view_title="血統見解",
                score_label="pedigree",
                axis_label="血統適性",
            )
        if article_input.agent_id == "workout_agent_v0":
            return self._render_specialist_article(
                article_input=article_input,
                title_suffix="調教評価",
                section_title="調教Agent印",
                view_title="調教見解",
                score_label="workout",
                axis_label="調教状態",
            )

        race = article_input.race
        marked = article_input.marked_horses
        context = article_input.article_context

        lines: list[str] = [
            f"{race.date} {race.course_name} {race.race_number}R {race.race_name} 予想",
            f"{race.surface} {race.distance}m / 馬場 {race.track_condition}",
            "",
            "印一覧",
            *self._build_mark_lines(marked),
            "",
            "見解",
            self._build_honmei_text(marked, context.low_confidence_race),
            self._build_taikou_text(marked, context.low_confidence_race),
            self._build_value_text(marked),
        ]

        bet_lines = self._build_bet_suggestion_lines(article_input.bet_suggestions or [])
        if bet_lines:
            lines.extend(["", "買い目案", *bet_lines])

        caution_lines = self._build_caution_lines(context)
        if caution_lines:
            lines.extend(["", "注意点", *caution_lines])

        lines.extend(["", "まとめ", self._build_summary_text(article_input)])
        return "\n".join(lines).strip()

    def _render_supervisor_article(self, article_input: ArticleInput) -> str:
        race = article_input.race
        marked = article_input.marked_horses
        context = article_input.article_context

        lines: list[str] = [
            f"{race.date} {race.course_name} {race.race_number}R {race.race_name} 統括予想",
            f"{race.surface} {race.distance}m / 馬場 {race.track_condition}",
            "",
            "統括印",
            *self._build_supervisor_mark_lines(marked),
            "",
            "統括コメント",
            self._build_supervisor_honmei_text(marked, context.low_confidence_race),
            self._build_supervisor_taikou_text(marked),
            self._build_supervisor_value_text(marked),
        ]

        bet_lines = self._build_bet_suggestion_lines(article_input.bet_suggestions or [])
        if bet_lines:
            lines.extend(["", "買い目案", *bet_lines])

        caution_lines = self._build_caution_lines(context)
        if caution_lines:
            lines.extend(["", "注意点", *caution_lines])

        lines.extend(["", "まとめ", self._build_supervisor_summary_text(article_input)])
        return "\n".join(lines).strip()

    @staticmethod
    def _build_supervisor_mark_lines(marked_horses: list[ArticleMarkedHorse]) -> list[str]:
        if not marked_horses:
            return ["明確な統括印はありません。"]

        lines: list[str] = []
        for horse in marked_horses:
            line = (
                f"{horse.mark} {horse.horse_name} "
                f"(人気 {format_optional_int(horse.popularity)}, 単勝 {format_optional_float(horse.win_odds)}, "
                f"統括score {format_optional_float(horse.strength_score)}, rank {format_optional_int(horse.strength_rank)}, "
                f"confidence {format_optional_float(horse.confidence)})"
            )
            if horse.supervisor_comment:
                line += f" / {horse.supervisor_comment}"
            lines.append(line)
        return lines

    def _build_supervisor_honmei_text(self, marked_horses: list[ArticleMarkedHorse], low_confidence_race: bool) -> str:
        honmei = self._find_mark(marked_horses, HONMEI_MARK)
        if honmei is None:
            return "本命は置かず、専門Agent間の見解差を確認したいレースです。"

        parts = [
            f"本命は{honmei.mark}{honmei.horse_name}です。",
            f"統括順位は{format_optional_int(honmei.strength_rank)}位、scoreは{format_optional_float(honmei.strength_score)}です。",
        ]
        if honmei.supervisor_comment:
            parts.append(honmei.supervisor_comment)
        if low_confidence_race or is_low_confidence(honmei):
            parts.append("ただし統括confidenceは高く見すぎず、相手関係の確認が必要です。")
        return " ".join(parts)

    def _build_supervisor_taikou_text(self, marked_horses: list[ArticleMarkedHorse]) -> str:
        taikou = self._find_mark(marked_horses, TAIKOU_MARK)
        if taikou is None:
            return "対抗は固定せず、上位候補の比較で見る形です。"

        parts = [
            f"対抗は{taikou.mark}{taikou.horse_name}です。",
            f"統括scoreは{format_optional_float(taikou.strength_score)}です。",
        ]
        if taikou.supervisor_comment:
            parts.append(taikou.supervisor_comment)
        return " ".join(parts)

    def _build_supervisor_value_text(self, marked_horses: list[ArticleMarkedHorse]) -> str:
        targets = [horse for horse in marked_horses if horse.mark in {VALUE_MARK, STAR_MARK}]
        if not targets:
            return "妙味寄りの候補は強くは出ていません。"

        fragments: list[str] = []
        for horse in targets[:2]:
            fragment = f"{horse.mark}{horse.horse_name}は専門Agent間の評価差を含めて押さえる候補です。"
            if horse.supervisor_comment:
                fragment += f" {horse.supervisor_comment}"
            fragments.append(fragment)
        return " ".join(fragments)

    @staticmethod
    def _build_supervisor_summary_text(article_input: ArticleInput) -> str:
        context = article_input.article_context
        if not article_input.marked_horses:
            return "統括Agentとしては、専門Agentの材料が十分に揃わず見送り寄りです。"
        return (
            f"{context.recommended_summary} を中心に、指数・条件・展開・血統・調教の見解を統合して確認します。"
            "最終判断は、専門Agentの一致度とconfidenceを重視したものです。"
        )

    def _render_pace_article(self, article_input: ArticleInput) -> str:
        race = article_input.race
        marked = article_input.marked_horses
        context = article_input.article_context

        lines: list[str] = [
            f"{race.date} {race.course_name} {race.race_number}R {race.race_name} ペース予想",
            f"{race.surface} {race.distance}m / 馬場 {race.track_condition}",
            "",
            "ペースAgent印",
            *self._build_pace_mark_lines(marked),
            "",
            "ペース見解",
            self._build_pace_honmei_text(marked, context.low_confidence_race),
            self._build_pace_taikou_text(marked),
            self._build_pace_third_text(marked),
        ]

        caution_lines = self._build_caution_lines(context)
        if caution_lines:
            lines.extend(["", "注意点", *caution_lines])

        lines.extend(["", "まとめ", self._build_pace_summary_text(article_input)])
        return "\n".join(lines).strip()

    @staticmethod
    def _build_pace_mark_lines(marked_horses: list[ArticleMarkedHorse]) -> list[str]:
        if not marked_horses:
            return ["明確なペース印対象はありません。"]

        lines: list[str] = []
        for horse in marked_horses:
            line = (
                f"{horse.mark} {horse.horse_name} "
                f"(人気 {format_optional_int(horse.popularity)}, 単勝 {format_optional_float(horse.win_odds)}, "
                f"pace {format_optional_float(horse.strength_score)}, rank {format_optional_int(horse.strength_rank)})"
            )
            if horse.mark in MAJOR_MARKS and horse.workout_supplement:
                line += f" / {horse.workout_supplement}"
            lines.append(line)
        return lines

    def _build_pace_honmei_text(self, marked_horses: list[ArticleMarkedHorse], low_confidence_race: bool) -> str:
        honmei = self._find_mark(marked_horses, HONMEI_MARK)
        if honmei is None:
            return "本命は置かず、展開材料を確認するレースとして扱います。"

        parts = [
            f"本命は{honmei.mark}{honmei.horse_name}です。",
            f"ペース適性順位は{format_optional_int(honmei.strength_rank)}位です。",
        ]
        if honmei.agent_commentary:
            parts.append(honmei.agent_commentary)
        elif honmei.positive_reasons:
            parts.append(f"評価材料は{format_reason_text(honmei.positive_reasons)}です。")
        if honmei.workout_supplement:
            parts.append(honmei.workout_supplement)
        if low_confidence_race or is_low_confidence(honmei):
            parts.append("ペース材料の信頼度は高く見すぎない扱いです。")
        return " ".join(parts)

    def _build_pace_taikou_text(self, marked_horses: list[ArticleMarkedHorse]) -> str:
        taikou = self._find_mark(marked_horses, TAIKOU_MARK)
        if taikou is None:
            return "対抗は固定せず、展開の噛み合いを広めに見ます。"

        parts = [
            f"対抗は{taikou.mark}{taikou.horse_name}です。",
            f"ペース面では{format_optional_int(taikou.strength_rank)}位評価です。",
        ]
        if taikou.agent_commentary:
            parts.append(taikou.agent_commentary)
        elif taikou.positive_reasons:
            parts.append(f"押さえたい材料は{format_reason_text(taikou.positive_reasons)}です。")
        if has_reason_text(taikou.negative_reasons):
            parts.append(f"一方で{format_reason_text(taikou.negative_reasons)}は確認点です。")
        if taikou.workout_supplement:
            parts.append(taikou.workout_supplement)
        return " ".join(parts)

    def _build_pace_third_text(self, marked_horses: list[ArticleMarkedHorse]) -> str:
        third = self._find_mark(marked_horses, VALUE_MARK)
        star = self._find_mark(marked_horses, STAR_MARK)
        targets = [horse for horse in [third, star] if horse is not None]
        if not targets:
            return "展開穴として強く拾いたい馬は今回は控えめです。"

        fragments: list[str] = []
        for horse in targets:
            reason = horse.agent_commentary or (format_reason_text(horse.positive_reasons) if horse.positive_reasons else "ペース面の噛み合い")
            fragment = (
                f"{horse.mark}{horse.horse_name}は展開が向いた場合の候補です。"
                f"ペース順位は{format_optional_int(horse.strength_rank)}位で、{reason}を評価します。"
            )
            if horse.mark in MAJOR_MARKS and horse.workout_supplement:
                fragment += f" {horse.workout_supplement}"
            fragments.append(fragment)
        return " ".join(fragments)

    @staticmethod
    def _build_pace_summary_text(article_input: ArticleInput) -> str:
        context = article_input.article_context
        if not article_input.marked_horses:
            return "ペースAgent単体では印を絞り切らず、他Agentの評価と合わせて確認したいレースです。"
        return f"{context.recommended_summary} を中心に、想定ペースと脚質の噛み合いを確認する見立てです。"

    def _render_specialist_article(
        self,
        *,
        article_input: ArticleInput,
        title_suffix: str,
        section_title: str,
        view_title: str,
        score_label: str,
        axis_label: str,
    ) -> str:
        race = article_input.race
        marked = article_input.marked_horses
        context = article_input.article_context

        lines: list[str] = [
            f"{race.date} {race.course_name} {race.race_number}R {race.race_name} {title_suffix}",
            f"{race.surface} {race.distance}m / 馬場 {race.track_condition}",
            "",
            section_title,
            *self._build_specialist_mark_lines(marked, score_label),
            "",
            view_title,
            self._build_specialist_top_text(marked, HONMEI_MARK, "本命", axis_label, context.low_confidence_race),
            self._build_specialist_top_text(marked, TAIKOU_MARK, "対抗", axis_label, context.low_confidence_race),
            self._build_specialist_third_text(marked, axis_label),
        ]

        caution_lines = self._build_caution_lines(context)
        if caution_lines:
            lines.extend(["", "注意点", *caution_lines])

        lines.extend(["", "まとめ", self._build_specialist_summary_text(article_input, axis_label)])
        return "\n".join(lines).strip()

    @staticmethod
    def _build_specialist_mark_lines(marked_horses: list[ArticleMarkedHorse], score_label: str) -> list[str]:
        if not marked_horses:
            return ["明確な印対象はありません。"]

        lines: list[str] = []
        for horse in marked_horses:
            line = (
                f"{horse.mark} {horse.horse_name} "
                f"(人気 {format_optional_int(horse.popularity)}, 単勝 {format_optional_float(horse.win_odds)}, "
                f"{score_label} {format_optional_float(horse.strength_score)}, rank {format_optional_int(horse.strength_rank)})"
            )
            if horse.mark in MAJOR_MARKS and horse.workout_supplement:
                line += f" / {horse.workout_supplement}"
            lines.append(line)
        return lines

    def _build_specialist_top_text(
        self,
        marked_horses: list[ArticleMarkedHorse],
        mark: str,
        label: str,
        axis_label: str,
        low_confidence_race: bool,
    ) -> str:
        horse = self._find_mark(marked_horses, mark)
        if horse is None:
            return f"{label}は固定せず、{axis_label}を他Agentと合わせて確認します。"

        parts = [
            f"{label}は{horse.mark}{horse.horse_name}です。",
            f"{axis_label}順位は{format_optional_int(horse.strength_rank)}位です。",
        ]
        if horse.agent_commentary:
            parts.append(horse.agent_commentary)
        elif horse.positive_reasons:
            parts.append(f"評価材料は{format_reason_text(horse.positive_reasons)}です。")
        if horse.negative_reasons and has_reason_text(horse.negative_reasons):
            parts.append(f"確認点は{format_reason_text(horse.negative_reasons)}です。")
        if horse.workout_supplement:
            parts.append(horse.workout_supplement)
        if low_confidence_race or is_low_confidence(horse):
            parts.append(f"{axis_label}の材料信頼度は高く見すぎない扱いです。")
        return " ".join(parts)

    def _build_specialist_third_text(self, marked_horses: list[ArticleMarkedHorse], axis_label: str) -> str:
        third = self._find_mark(marked_horses, VALUE_MARK)
        star = self._find_mark(marked_horses, STAR_MARK)
        targets = [horse for horse in [third, star] if horse is not None]
        if not targets:
            return f"{axis_label}の補助候補は今回は控えめです。"

        fragments: list[str] = []
        for horse in targets:
            reason = horse.agent_commentary or (format_reason_text(horse.positive_reasons) if horse.positive_reasons else axis_label)
            fragment = (
                f"{horse.mark}{horse.horse_name}は{axis_label}から拾う候補です。"
                f"順位は{format_optional_int(horse.strength_rank)}位で、{reason}を評価します。"
            )
            if horse.mark in MAJOR_MARKS and horse.workout_supplement:
                fragment += f" {horse.workout_supplement}"
            fragments.append(fragment)
        return " ".join(fragments)

    @staticmethod
    def _build_specialist_summary_text(article_input: ArticleInput, axis_label: str) -> str:
        context = article_input.article_context
        if not article_input.marked_horses:
            return f"このAgent単体では印を絞り切らず、{axis_label}を補助材料として扱います。"
        return f"{context.recommended_summary} を中心に、{axis_label}の観点から確認する見立てです。"

    @staticmethod
    def _build_mark_lines(marked_horses: list[ArticleMarkedHorse]) -> list[str]:
        if not marked_horses:
            return ["明確な印対象はありません。"]

        lines: list[str] = []
        for horse in marked_horses:
            line = (
                f"{horse.mark} {horse.horse_name} "
                f"(人気 {format_optional_int(horse.popularity)}, 単勝 {format_optional_float(horse.win_odds)}, "
                f"strength {format_optional_float(horse.strength_score)}, value {format_optional_float(horse.value_score)})"
            )
            if horse.mark in MAJOR_MARKS and horse.workout_supplement:
                line += f" / {horse.workout_supplement}"
            lines.append(line)
        return lines

    def _build_honmei_text(self, marked_horses: list[ArticleMarkedHorse], low_confidence_race: bool) -> str:
        honmei = self._find_mark(marked_horses, HONMEI_MARK)
        if honmei is None:
            return "本命は置かず、相手比較を重視するレースです。"

        parts = [
            f"本命は{honmei.mark}{honmei.horse_name}です。",
            f"strength順位は{format_optional_int(honmei.strength_rank)}位で、総合評価の軸にしました。",
        ]
        if honmei.agent_commentary:
            parts.append(honmei.agent_commentary)
        elif honmei.positive_reasons:
            parts.append(f"主な評価材料は{honmei.positive_reasons}です。")
        if honmei.workout_supplement:
            parts.append(honmei.workout_supplement)
        if low_confidence_race or is_low_confidence(honmei):
            parts.append("レース全体の信頼度はやや低めとして扱います。")
        return " ".join(parts)

    def _build_taikou_text(self, marked_horses: list[ArticleMarkedHorse], low_confidence_race: bool) -> str:
        taikou = self._find_mark(marked_horses, TAIKOU_MARK)
        if taikou is None:
            return "対抗は固定せず、印上位を横並びで見ます。"

        parts = [
            f"対抗は{taikou.mark}{taikou.horse_name}です。",
            f"strength順位は{format_optional_int(taikou.strength_rank)}位です。",
        ]
        if taikou.agent_commentary:
            parts.append(taikou.agent_commentary)
        elif taikou.positive_reasons:
            parts.append(f"押さえたい材料は{format_reason_text(taikou.positive_reasons)}です。")
        if has_reason_text(taikou.negative_reasons):
            parts.append(f"一方で{format_reason_text(taikou.negative_reasons)}は気になる点です。")
        if taikou.workout_supplement:
            parts.append(taikou.workout_supplement)
        if low_confidence_race or is_low_confidence(taikou):
            parts.append("信頼度は高めすぎずに見ます。")
        return " ".join(parts)

    def _build_value_text(self, marked_horses: list[ArticleMarkedHorse]) -> str:
        value = self._find_mark(marked_horses, VALUE_MARK)
        star = self._find_mark(marked_horses, STAR_MARK)
        targets = [horse for horse in [value, star] if horse is not None]
        if not targets:
            return "妙味寄りで強く拾う馬は今回は見送りです。"

        fragments: list[str] = []
        for horse in targets:
            reason = horse.agent_commentary or horse.positive_reasons or "人気とのズレ"
            fragment = f"{horse.mark}{horse.horse_name}は妙味候補です。value順位は{format_optional_int(horse.value_rank)}位で、{reason}を評価しました。"
            if horse.mark in MAJOR_MARKS and horse.workout_supplement:
                fragment += f" {horse.workout_supplement}"
            fragments.append(fragment)
        return " ".join(fragments)

    @staticmethod
    def _build_caution_lines(context: object) -> list[str]:
        lines: list[str] = []
        if context.caution_summary:
            lines.append(context.caution_summary)
        if context.low_confidence_race:
            lines.append("信頼度低めのレースとして強弱をつけすぎない見方が無難です。")
        return lines

    def _build_summary_text(self, article_input: ArticleInput) -> str:
        context = article_input.article_context
        marked = article_input.marked_horses
        if not marked:
            return "印は絞り切れず、レース全体をフラットに確認したい組み合わせです。"

        if context.low_confidence_race:
            return f"{context.recommended_summary} を中心に見ますが、断定は避けたいレースです。"
        return f"{context.recommended_summary} を中心に組み立てる形です。妙味候補とのバランスも確認したいところです。"

    @staticmethod
    def _find_mark(marked_horses: list[ArticleMarkedHorse], mark: str) -> ArticleMarkedHorse | None:
        for horse in marked_horses:
            if horse.mark == mark:
                return horse
        return None

    @staticmethod
    def _build_bet_suggestion_lines(bet_suggestions: list[ArticleBetSuggestion]) -> list[str]:
        if not bet_suggestions:
            return []
        lines = [
            "※買い目は予想印から作るMVP案です。記事公開時点の参考オッズであり、直前オッズとは異なる可能性があります。"
        ]
        for suggestion in bet_suggestions:
            horses = " - ".join(suggestion.horse_names) if suggestion.horse_names else suggestion.selection_key
            odds_text = format_odds_reference(suggestion)
            reason = f" / {suggestion.reason}" if suggestion.reason else ""
            lines.append(
                f"- {format_bet_type(suggestion.bet_type)} {suggestion.selection_key} ({horses}) "
                f"{suggestion.stake_unit}点 / confidence {format_optional_float(suggestion.confidence)} / {odds_text}{reason}"
            )
        return lines


def format_optional_int(value: int | None) -> str:
    return "-" if value is None else str(value)


def format_optional_float(value: float | None) -> str:
    if value is None:
        return "-"
    return f"{value:.1f}"


def is_low_confidence(horse: ArticleMarkedHorse) -> bool:
    return horse.confidence is None or horse.confidence < 0.5


def has_reason_text(value: str | None) -> bool:
    if value is None:
        return False
    if not value.strip() or value.strip() == "[]":
        return False
    return bool(format_reason_text(value))


def format_reason_text(value: str | None) -> str:
    if value is None:
        return ""
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return value
    if isinstance(parsed, list):
        return " / ".join(str(item) for item in parsed)
    return str(parsed)


def format_bet_type(value: str) -> str:
    mapping = {
        "WIDE": "ワイド",
        "QUINELLA": "馬連",
        "TRIO": "三連複",
        "WIN": "単勝",
        "PLACE": "複勝",
    }
    return mapping.get(value, value)


def format_odds_reference(suggestion: ArticleBetSuggestion) -> str:
    if suggestion.odds_min is not None or suggestion.odds_max is not None:
        return f"参考オッズ {format_optional_float(suggestion.odds_min)}〜{format_optional_float(suggestion.odds_max)}倍"
    if suggestion.odds is not None:
        return f"参考オッズ {format_optional_float(suggestion.odds)}倍"
    return "参考オッズ未取得"
