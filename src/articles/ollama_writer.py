from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from src.articles.article_input_schema import ArticleInput


DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_OLLAMA_MODEL = "llama3.1:8b"
HONMEI_MARK = "\u25ce"


@dataclass(frozen=True)
class OllamaArticleConfig:
    base_url: str = DEFAULT_OLLAMA_BASE_URL
    model: str = DEFAULT_OLLAMA_MODEL
    temperature: float = 0.3
    timeout_seconds: int = 120


class OllamaArticleWriter:
    def __init__(self, config: OllamaArticleConfig | None = None) -> None:
        self._config = config or OllamaArticleConfig()

    def generate(self, article_input: ArticleInput, source_markdown: str) -> str:
        prompt = build_ollama_article_prompt(article_input, source_markdown)
        payload = {
            "model": self._config.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": self._config.temperature,
            },
        }
        request = urllib.request.Request(
            url=self._config.base_url.rstrip("/") + "/api/generate",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._config.timeout_seconds) as response:
                raw = response.read().decode("utf-8")
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Ollama request failed: {exc}") from exc

        parsed = json.loads(raw)
        generated = parsed.get("response")
        if not isinstance(generated, str) or not generated.strip():
            raise RuntimeError("Ollama response did not include generated text.")
        return generated.strip()


def build_ollama_article_prompt(article_input: ArticleInput, source_markdown: str) -> str:
    race = article_input.race
    marked = article_input.marked_horses
    has_honmei = any(horse.mark == HONMEI_MARK for horse in marked)
    marked_lines = "\n".join(_format_marked_horse_line(horse) for horse in marked)
    agent_component_lines = build_agent_component_lines(article_input)
    bet_suggestion_lines = build_bet_suggestion_lines(article_input)
    race_condition = format_race_condition(
        course_name=race.course_name,
        surface=race.surface,
        distance=race.distance,
        track_condition=race.track_condition,
    )

    honmei_heading = "本命の理由" if has_honmei else "中心候補の理由"
    honmei_rule = (
        "◎がいない場合は「本命」「本命馬」という語を使わず、「中心候補」「上位候補」と表現する。"
        if not has_honmei
        else "◎がいる場合は、◎を本命として扱う。"
    )

    return f"""あなたは競馬メディアの記事編集者です。
以下の予想素材をもとに、WordPress下書き用の日本語Markdown記事を作成してください。

重要な制約:
- 的中保証、断定、過度な煽りはしない。
- 買い目案がない場合は買い目を書かない。
- 買い目案がある場合のみ、記事末尾に「買い目案」として短く書く。
- 買い目案は推奨の断定ではなく、予想印から作ったMVP案として扱う。
- オッズは前日または当日朝時点の参考値の可能性があるため、直前オッズ前提の期待値表現はしない。
- スコアは根拠として扱い、絶対評価のように見せない。
- 各Agentの材料は「参考材料」として表現する。
- 調教コメントは調教Agentの材料としてのみ扱い、他Agentの根拠に混ぜない。
- 専門Agentのスコアが低い場合でも「馬が弱い」とは断定せず、「この観点では強調材料になりにくい」と表現する。
- 馬場、距離、コースは人間向け表記にする。
- コード値やJSONを本文にそのまま出さない。
- 出力はMarkdown本文のみ。前置きや説明は不要。
- {honmei_rule}

記事構成:
1. レース概要
2. 予想印
3. {honmei_heading}
4. 相手候補・妙味候補
5. Agent別の見方
6. 注意点
7. 買い目案
8. まとめ

レース:
- race_id: {race.race_id}
- 日付: {race.date}
- 競馬場: {format_course_name(race.course_name)}
- レース: {race.race_number}R {race.race_name}
- 条件: {race_condition}
- agent_id: {article_input.agent_id}
- prediction_run_id: {article_input.prediction_run_id}
- ◎あり: {"yes" if has_honmei else "no"}

印と根拠:
{marked_lines or "- 印付きの馬はいません。"}

専門Agentサマリー:
{agent_component_lines or "- 専門Agentサマリーはありません。"}

買い目案:
{bet_suggestion_lines or "- 買い目案はありません。"}

テンプレート記事素材:
{source_markdown}
"""


def _format_marked_horse_line(horse: Any) -> str:
    points = _join_texts(horse.evaluation_points) or _reason_text(horse.positive_reasons)
    cautions = _join_texts(horse.negative_points) or _reason_text(horse.negative_reasons)
    return (
        f"- {horse.mark or '-'} {horse.horse_name}: "
        f"score={_fmt(horse.strength_score)}, "
        f"rank={_fmt(horse.strength_rank)}, "
        f"confidence={_fmt(horse.confidence)}, "
        f"人気={_fmt(horse.popularity)}, "
        f"単勝={_fmt(horse.win_odds)}, "
        f"根拠={horse.agent_commentary or horse.evaluation_summary or points or '-'}, "
        f"内訳={horse.score_breakdown or '-'}, "
        f"評価ポイント={points or '-'}, "
        f"確認点={cautions or '-'}"
    )


def build_agent_component_lines(article_input: ArticleInput) -> str:
    lines: list[str] = []
    for horse in article_input.marked_horses:
        components = horse.agent_components
        if not isinstance(components, dict):
            continue
        lines.append(f"- {horse.mark or '-'}{horse.horse_name}:")
        for agent_id in ["index_agent_v0", "condition_agent_v0", "pace_agent_v0", "pedigree_agent_v0", "workout_agent_v0"]:
            component = components.get(agent_id)
            if not isinstance(component, dict):
                continue
            lines.append(
                "  - "
                f"{agent_label(agent_id)}: "
                f"rank={_fmt(component.get('rank'))}, "
                f"score={_fmt(component.get('normalized_score'), component.get('raw_score'))}, "
                f"evidence={_fmt(component.get('evidence_confidence'), component.get('confidence'))}, "
                f"prediction_conf={_fmt(component.get('prediction_confidence'))}"
            )
    return "\n".join(lines)


def build_bet_suggestion_lines(article_input: ArticleInput) -> str:
    suggestions = article_input.bet_suggestions or []
    lines: list[str] = []
    for suggestion in suggestions:
        horse_names = " - ".join(suggestion.horse_names) if suggestion.horse_names else suggestion.selection_key
        odds_text = _format_bet_odds(suggestion)
        lines.append(
            f"- {format_bet_type(suggestion.bet_type)} {suggestion.selection_key} ({horse_names}): "
            f"stake={suggestion.stake_unit}, confidence={_fmt(suggestion.confidence)}, "
            f"{odds_text}, reason={suggestion.reason or '-'}, note={suggestion.expected_return_note or '-'}"
        )
    return "\n".join(lines)


def format_race_condition(
    *,
    course_name: str,
    surface: str,
    distance: int,
    track_condition: str,
) -> str:
    return (
        f"{format_course_name(course_name)} "
        f"{format_surface(surface)}{distance}m / "
        f"馬場 {format_track_condition(track_condition)}"
    )


def format_course_name(value: str) -> str:
    mapping = {
        "Sapporo": "札幌",
        "Hakodate": "函館",
        "Fukushima": "福島",
        "Niigata": "新潟",
        "Tokyo": "東京",
        "Nakayama": "中山",
        "Chukyo": "中京",
        "Kyoto": "京都",
        "Hanshin": "阪神",
        "Kokura": "小倉",
    }
    return mapping.get(str(value), str(value))


def format_surface(value: str) -> str:
    text = str(value)
    if text in {"芝", "ダート", "障害"}:
        return text
    try:
        code = int(text)
    except ValueError:
        return text
    if 10 <= code <= 18:
        return "芝"
    if 20 <= code <= 29:
        return "ダート"
    if 50 <= code <= 59:
        return "障害"
    return text


def format_track_condition(value: str) -> str:
    mapping = {
        "0": "不明",
        "1": "良",
        "2": "稍重",
        "3": "重",
        "4": "不良",
        "良": "良",
        "稍重": "稍重",
        "重": "重",
        "不良": "不良",
    }
    return mapping.get(str(value), str(value))


def agent_label(agent_id: str) -> str:
    mapping = {
        "index_agent_v0": "指数",
        "condition_agent_v0": "条件",
        "pace_agent_v0": "展開",
        "pedigree_agent_v0": "血統",
        "workout_agent_v0": "調教",
    }
    return mapping.get(agent_id, agent_id)


def format_bet_type(value: str) -> str:
    mapping = {
        "WIDE": "ワイド",
        "QUINELLA": "馬連",
        "TRIO": "三連複",
        "WIN": "単勝",
        "PLACE": "複勝",
    }
    return mapping.get(value, value)


def _format_bet_odds(suggestion: Any) -> str:
    if suggestion.odds_min is not None or suggestion.odds_max is not None:
        return f"reference_odds={_fmt(suggestion.odds_min)}〜{_fmt(suggestion.odds_max)}"
    if suggestion.odds is not None:
        return f"reference_odds={_fmt(suggestion.odds)}"
    return "reference_odds=not_available"


def _fmt(*values: Any) -> str:
    for value in values:
        if value is None:
            continue
        if isinstance(value, float):
            return f"{value:.1f}"
        return str(value)
    return "-"


def _join_texts(value: Any) -> str:
    if not value:
        return ""
    if isinstance(value, list):
        return " / ".join(str(item) for item in value if str(item).strip())
    return _reason_text(str(value))


def _reason_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return _join_texts(value)
    text = str(value).strip()
    if not text or text == "[]":
        return ""
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return text
    if isinstance(parsed, list):
        return _join_texts(parsed)
    return str(parsed)
