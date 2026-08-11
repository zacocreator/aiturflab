from __future__ import annotations

import argparse
import html
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.articles.article_input_builder import ArticleInputBuilder
from src.articles.article_input_schema import ArticleInput
from src.articles.template_writer import TemplateArticleWriter


DEFAULT_DB_PATH = r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db"
AGENT_LABELS = {
    "supervisor_agent_v0": "統括",
    "index_agent_v0": "指数",
    "condition_agent_v0": "条件",
    "pace_agent_v0": "展開",
    "pedigree_agent_v0": "血統",
    "workout_agent_v0": "調教",
}
AGENT_ORDER = {
    "supervisor_agent_v0": 0,
    "index_agent_v0": 1,
    "condition_agent_v0": 2,
    "pace_agent_v0": 3,
    "pedigree_agent_v0": 4,
    "workout_agent_v0": 5,
}


@dataclass(frozen=True)
class AgentRun:
    agent_id: str
    prediction_run_id: str


@dataclass(frozen=True)
class ArticlePreview:
    agent_run: AgentRun
    article_input: ArticleInput | None
    body_markdown: str | None
    error: str | None = None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build a static HTML page for reviewing prediction article text.")
    parser.add_argument("--db-path", default=DEFAULT_DB_PATH)
    parser.add_argument("--race-id", required=True)
    parser.add_argument(
        "--agent-run",
        action="append",
        default=[],
        help="AGENT_ID=PREDICTION_RUN_ID. If omitted, all saved agent predictions for the race are used.",
    )
    parser.add_argument("--output", default=None, help="Output HTML path")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    output_path = Path(args.output) if args.output else PROJECT_ROOT / "docs" / "preview" / f"prediction_text_review_{args.race_id}.html"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    agent_runs = parse_agent_runs(args.agent_run) if args.agent_run else discover_agent_runs(args.db_path, args.race_id)
    previews = build_previews(args.db_path, args.race_id, agent_runs)
    race = load_race(args.db_path, args.race_id)
    output_path.write_text(render_html(race, previews), encoding="utf-8")
    print(str(output_path))


def parse_agent_runs(values: list[str]) -> list[AgentRun]:
    result: list[AgentRun] = []
    for value in values:
        if "=" not in value:
            raise SystemExit("--agent-run must use AGENT_ID=PREDICTION_RUN_ID format.")
        agent_id, prediction_run_id = value.split("=", 1)
        result.append(AgentRun(agent_id=agent_id.strip(), prediction_run_id=prediction_run_id.strip()))
    return sorted(result, key=lambda item: (AGENT_ORDER.get(item.agent_id, 99), item.agent_id, item.prediction_run_id))


def discover_agent_runs(db_path: str, race_id: str) -> list[AgentRun]:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT
              ap.agent_id,
              ap.prediction_run_id,
              COUNT(*) AS row_count,
              COALESCE(MAX(pr.created_at), MAX(ap.generated_at), MAX(ap.created_at)) AS latest_at
            FROM agent_predictions ap
            LEFT JOIN prediction_runs pr
              ON pr.prediction_run_id = ap.prediction_run_id
            WHERE ap.race_id = ?
            GROUP BY ap.agent_id, ap.prediction_run_id
            ORDER BY ap.agent_id, latest_at DESC
            """,
            [race_id],
        ).fetchall()
    finally:
        conn.close()

    latest_by_agent: dict[str, AgentRun] = {}
    for row in rows:
        agent_id = str(row["agent_id"])
        if agent_id not in latest_by_agent:
            latest_by_agent[agent_id] = AgentRun(agent_id=agent_id, prediction_run_id=str(row["prediction_run_id"]))
    return sorted(latest_by_agent.values(), key=lambda item: (AGENT_ORDER.get(item.agent_id, 99), item.agent_id))


def build_previews(db_path: str, race_id: str, agent_runs: list[AgentRun]) -> list[ArticlePreview]:
    builder = ArticleInputBuilder(db_path)
    writer = TemplateArticleWriter(db_path)
    previews: list[ArticlePreview] = []
    for agent_run in agent_runs:
        try:
            article_input = builder.build(
                prediction_run_id=agent_run.prediction_run_id,
                race_id=race_id,
                agent_id=agent_run.agent_id,
            )
            body_markdown = writer.render(article_input)
            previews.append(ArticlePreview(agent_run=agent_run, article_input=article_input, body_markdown=body_markdown))
        except Exception as exc:  # noqa: BLE001 - review page should show per-agent failures.
            previews.append(ArticlePreview(agent_run=agent_run, article_input=None, body_markdown=None, error=str(exc)))
    return previews


def load_race(db_path: str, race_id: str) -> dict[str, Any]:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            """
            SELECT race_id, date, course_name, race_no, race_name, surface, distance, track_condition
            FROM races
            WHERE race_id = ?
            """,
            [race_id],
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise SystemExit(f"Race not found: {race_id}")
    return dict(row)


def render_html(race: dict[str, Any], previews: list[ArticlePreview]) -> str:
    cards = "\n".join(render_preview_card(preview) for preview in previews)
    title = f"{race['date']} {race['course_name']} {race['race_no']}R {race['race_name']} 予想テキスト確認"
    return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)}</title>
  <style>
    :root {{
      --bg: #f6f1e8;
      --paper: #fffaf0;
      --ink: #26221c;
      --muted: #71685b;
      --line: #ded2bf;
      --accent: #b6472f;
      --accent-2: #234f4d;
    }}
    body {{
      margin: 0;
      font-family: "Yu Mincho", "Hiragino Mincho ProN", "Noto Serif JP", serif;
      background: radial-gradient(circle at top left, #fff7df 0, var(--bg) 38%, #eadfce 100%);
      color: var(--ink);
      line-height: 1.7;
    }}
    header {{
      padding: 32px 40px 20px;
      border-bottom: 1px solid var(--line);
    }}
    h1 {{
      margin: 0 0 8px;
      font-size: clamp(24px, 4vw, 42px);
      letter-spacing: .04em;
    }}
    .race-meta {{
      color: var(--muted);
      font-size: 14px;
    }}
    main {{
      padding: 24px 40px 48px;
      display: grid;
      gap: 24px;
    }}
    .agent-card {{
      background: rgba(255,250,240,.92);
      border: 1px solid var(--line);
      border-radius: 18px;
      box-shadow: 0 18px 45px rgba(60, 44, 22, .08);
      overflow: hidden;
    }}
    .agent-head {{
      display: flex;
      justify-content: space-between;
      gap: 16px;
      padding: 18px 22px;
      background: linear-gradient(90deg, rgba(182,71,47,.12), rgba(35,79,77,.08));
      border-bottom: 1px solid var(--line);
    }}
    .agent-name {{
      font-size: 22px;
      font-weight: 700;
    }}
    .run-id {{
      font-size: 12px;
      color: var(--muted);
      word-break: break-all;
      text-align: right;
    }}
    .content {{
      padding: 20px 22px 24px;
      display: grid;
      grid-template-columns: minmax(280px, 0.9fr) minmax(360px, 1.4fr);
      gap: 22px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 14px;
      background: rgba(255,255,255,.45);
    }}
    th, td {{
      border-bottom: 1px solid var(--line);
      padding: 7px 8px;
      vertical-align: top;
    }}
    th {{
      color: var(--accent-2);
      text-align: left;
      white-space: nowrap;
    }}
    .mark {{
      color: var(--accent);
      font-weight: 700;
      font-size: 18px;
    }}
    pre {{
      white-space: pre-wrap;
      margin: 0;
      padding: 18px;
      border-radius: 14px;
      background: #211e19;
      color: #fff8e8;
      font-family: "Yu Gothic", "Meiryo", sans-serif;
      font-size: 14px;
      overflow: auto;
    }}
    .error {{
      padding: 18px 22px;
      color: #8f2617;
      background: #fff1ed;
    }}
    @media (max-width: 900px) {{
      header, main {{ padding-left: 18px; padding-right: 18px; }}
      .content {{ grid-template-columns: 1fr; }}
      .agent-head {{ flex-direction: column; }}
      .run-id {{ text-align: left; }}
    }}
  </style>
</head>
<body>
  <header>
    <h1>{escape(title)}</h1>
    <div class="race-meta">race_id: {escape(race['race_id'])} / {escape(race['surface'])} {escape(str(race['distance']))}m / 馬場 {escape(str(race['track_condition']))}</div>
  </header>
  <main>
    {cards}
  </main>
</body>
</html>
"""


def render_preview_card(preview: ArticlePreview) -> str:
    label = AGENT_LABELS.get(preview.agent_run.agent_id, preview.agent_run.agent_id)
    if preview.error:
        return f"""
    <section class="agent-card">
      <div class="agent-head">
        <div class="agent-name">{escape(label)}</div>
        <div class="run-id">{escape(preview.agent_run.prediction_run_id)}</div>
      </div>
      <div class="error">{escape(preview.error)}</div>
    </section>
"""

    assert preview.article_input is not None
    assert preview.body_markdown is not None
    marked_table = render_marked_table(preview.article_input)
    return f"""
    <section class="agent-card">
      <div class="agent-head">
        <div>
          <div class="agent-name">{escape(label)}</div>
          <div>{escape(preview.agent_run.agent_id)}</div>
        </div>
        <div class="run-id">{escape(preview.agent_run.prediction_run_id)}</div>
      </div>
      <div class="content">
        <div>
          <h2>印と素材</h2>
          {marked_table}
        </div>
        <div>
          <h2>本文preview</h2>
          <pre>{escape(preview.body_markdown)}</pre>
        </div>
      </div>
    </section>
"""


def render_marked_table(article_input: ArticleInput) -> str:
    if not article_input.marked_horses:
        return "<p>表示対象の印はありません。</p>"

    rows = []
    for horse in article_input.marked_horses:
        rationale = format_rationale(article_input.agent_id, horse)
        rows.append(
            "<tr>"
            f"<td class=\"mark\">{escape(horse.mark or '')}</td>"
            f"<td>{escape(horse.horse_name)}</td>"
            f"<td>{escape(format_optional(horse.popularity))}</td>"
            f"<td>{escape(format_optional(horse.win_odds))}</td>"
            f"<td>{escape(format_optional(horse.strength_score))}</td>"
            f"<td>{escape(format_optional(horse.strength_rank))}</td>"
            f"<td>{escape(format_optional(horse.confidence))}</td>"
            f"<td>{rationale}</td>"
            "</tr>"
        )
    return (
        "<table>"
        "<thead><tr><th>印</th><th>馬</th><th>人気</th><th>単勝</th><th>score</th><th>rank</th><th>conf</th><th>根拠</th></tr></thead>"
        "<tbody>"
        + "".join(rows)
        + "</tbody></table>"
    )


def format_rationale(agent_id: str, horse: object) -> str:
    parts: list[str] = []
    commentary = getattr(horse, "agent_commentary", None)
    breakdown = getattr(horse, "score_breakdown", None)
    evaluation_points = getattr(horse, "evaluation_points", None) or []
    negative_points = getattr(horse, "negative_points", None) or []

    if commentary:
        parts.append(f"<div><strong>見立て:</strong> {escape(commentary)}</div>")
    if breakdown:
        parts.append(f"<div><strong>内訳:</strong> {escape(breakdown)}</div>")
    if evaluation_points:
        points = " / ".join(str(item) for item in evaluation_points[:3])
        parts.append(f"<div><strong>評価:</strong> {escape(points)}</div>")
    if negative_points:
        points = " / ".join(str(item) for item in negative_points[:2])
        parts.append(f"<div><strong>確認:</strong> {escape(points)}</div>")
    if agent_id == "workout_agent_v0" and getattr(horse, "workout_supplement", None):
        parts.append(f"<div><strong>調教補足:</strong> {escape(getattr(horse, 'workout_supplement'))}</div>")
    return "".join(parts)


def format_optional(value: object) -> str:
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:.1f}"
    return str(value)


def escape(value: object) -> str:
    return html.escape(str(value), quote=True)


if __name__ == "__main__":
    main()
