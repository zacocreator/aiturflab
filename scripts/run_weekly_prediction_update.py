from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = Path(r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db")
DEFAULT_MAIN_CONFIG = PROJECT_ROOT / "config" / "local.main_snapshot.json"
DEFAULT_WP_CONFIG = PROJECT_ROOT / "config" / "local.wordpress.json"
DEFAULT_BATCH_EXE = (
    PROJECT_ROOT
    / "jvlink-batch"
    / "src"
    / "JvDataBatch"
    / "bin"
    / "x86"
    / "Debug"
    / "net8.0-windows"
    / "JvDataBatch.exe"
)
DEFAULT_AGENT_ID = "index_llm_character_agent_v0"
DEFAULT_MODEL = "gemma4:31b-cloud"


@dataclass
class StepResult:
    name: str
    ok: bool
    command: list[str] = field(default_factory=list)
    returncode: int | None = None
    stdout: str = ""
    stderr: str = ""


@dataclass
class RacePublishResult:
    race_id: str
    ok: bool
    character_run_id: str
    wordpress_post_id: str | None = None
    wordpress_url: str | None = None
    failed_step: str | None = None
    error: str = ""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run weekly racecard prediction update.")
    parser.add_argument("--date", required=True, help="Target race date: YYYY-MM-DD.")
    parser.add_argument(
        "--mode",
        choices=["prediction-wordpress", "prediction-only", "fetch-only"],
        default="prediction-wordpress",
    )
    parser.add_argument("--db-path", default=str(DEFAULT_DB_PATH))
    parser.add_argument("--main-config-path", default=str(DEFAULT_MAIN_CONFIG))
    parser.add_argument("--wordpress-config-path", default=str(DEFAULT_WP_CONFIG))
    parser.add_argument("--batch-exe", default=str(DEFAULT_BATCH_EXE))
    parser.add_argument(
        "--entries-from-date",
        default=None,
        help="Start date/time for racecard sync. Defaults to target date minus 1 day.",
    )
    parser.add_argument("--agent-id", default=DEFAULT_AGENT_ID)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--race-id", action="append", default=[], help="Limit to one or more race_id values.")
    parser.add_argument("--skip-entries", action="store_true")
    parser.add_argument("--skip-odds", action="store_true")
    parser.add_argument("--skip-schema-check", action="store_true", default=True)
    parser.add_argument("--enforce-wp-schema", action="store_true", help="Do not pass --skip-schema-check.")
    parser.add_argument("--wp-status", default="draft")
    parser.add_argument("--race-status", choices=["scheduled", "published", "finalized"], default="published")
    parser.add_argument("--report-dir", default=str(PROJECT_ROOT / "docs" / "operations" / "reports"))
    parser.add_argument("--continue-on-publish-error", action="store_true")
    return parser


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    args = build_parser().parse_args()
    target_date = date.fromisoformat(args.date)
    ymd = target_date.strftime("%Y%m%d")
    entries_from = args.entries_from_date or (target_date - timedelta(days=1)).isoformat()
    db_path = Path(args.db_path)
    report_dir = Path(args.report_dir)
    report_dir.mkdir(parents=True, exist_ok=True)

    ensure_exists(Path(args.batch_exe), "JvDataBatch.exe")
    ensure_exists(db_path, "SQLite DB")
    ensure_exists(Path(args.main_config_path), "main JV-Link config")
    if args.mode == "prediction-wordpress":
        ensure_exists(Path(args.wordpress_config_path), "WordPress config")

    all_steps: list[StepResult] = []
    publish_results: list[RacePublishResult] = []
    odds_failures: list[dict[str, Any]] = []
    blocked_by_fetch_error = False

    if not args.skip_entries:
        entry_step = run_step(
            "sync_entries",
            [
                args.batch_exe,
                "sync-entries",
                "--from",
                entries_from,
                "--to",
                target_date.isoformat(),
                "--dataspec",
                "RACE",
                "--option",
                "2",
                "--config",
                args.main_config_path,
            ],
        )
        all_steps.append(entry_step)
        if not entry_step.ok:
            blocked_by_fetch_error = True
            print("Entry sync failed. Prediction steps will be skipped and the report will be written.")

    race_ids = args.race_id or list_race_ids(db_path, ymd)
    if not race_ids:
        blocked_by_fetch_error = True
        print(f"No racecard race_ids found for {target_date.isoformat()}. Prediction steps will be skipped.")

    if not args.skip_odds and not blocked_by_fetch_error:
        bulk = run_step(
            "sync_odds_bulk",
            [
                args.batch_exe,
                "sync-odds",
                "--race-id",
                ",".join(race_ids),
                "--dataspec",
                "0B30",
                "--config",
                args.main_config_path,
            ],
        )
        all_steps.append(bulk)
        if not bulk.ok:
            for race_id in race_ids:
                before = count_odds_rows(db_path, race_id)
                step = run_step(
                    f"sync_odds_{race_id}",
                    [
                        args.batch_exe,
                        "sync-odds",
                        "--race-id",
                        race_id,
                        "--dataspec",
                        "0B30",
                        "--config",
                        args.main_config_path,
                    ],
                )
                after = count_odds_rows(db_path, race_id)
                all_steps.append(step)
                if not step.ok:
                    odds_failures.append(
                        {
                            "race_id": race_id,
                            "before_rows": before,
                            "after_rows": after,
                            "error": tail(step.stderr or step.stdout),
                        }
                    )
            if odds_failures:
                blocked_by_fetch_error = True
                print("Odds sync failed for some races. Prediction steps will be skipped and the report will be written.")

    score_run_id = f"racecard_prediction_{ymd}_all_{ymd}"
    if args.mode != "fetch-only" and not blocked_by_fetch_error:
        all_steps.append(
            run_step(
                "score_agent_run",
                [
                    sys.executable,
                    str(PROJECT_ROOT / "scripts" / "run_racecard_prediction_save.py"),
                    "--racecard-db-path",
                    str(db_path),
                    "--feature-db-path",
                    str(db_path),
                    "--prediction-run-id",
                    score_run_id,
                    *race_id_args_or_date(args.race_id, target_date),
                ],
            )
        )
        require_last_ok(all_steps)

        for race_id in race_ids:
            result = run_article_flow_for_race(
                args=args,
                db_path=db_path,
                score_run_id=score_run_id,
                ymd=ymd,
                race_id=race_id,
            )
            publish_results.append(result)
            print(f"{race_id} {'OK' if result.ok else 'FAIL'} {result.wordpress_post_id or ''}")
            if not result.ok and not args.continue_on_publish_error:
                break

    verification = verify_outputs(
        db_path=db_path,
        ymd=ymd,
        race_ids=race_ids,
        score_run_id=score_run_id,
        agent_id=args.agent_id,
        expect_articles=args.mode != "fetch-only",
    )
    report_path = write_report(
        report_dir=report_dir,
        target_date=target_date,
        mode=args.mode,
        race_ids=race_ids,
        score_run_id=score_run_id,
        steps=all_steps,
        publish_results=publish_results,
        verification=verification,
        odds_failures=odds_failures,
    )
    print(json.dumps({"report_path": str(report_path), "verification": verification}, ensure_ascii=False, indent=2))

    failed_publishes = [item for item in publish_results if not item.ok]
    failed_steps = [step for step in all_steps if not step.ok]
    if verification["issues"] or odds_failures or failed_publishes or failed_steps or blocked_by_fetch_error:
        raise SystemExit(1)


def ensure_exists(path: Path, label: str) -> None:
    if not path.exists():
        raise SystemExit(f"{label} not found: {path}")


def run_step(name: str, command: list[str]) -> StepResult:
    print(f"## {name}")
    print(" ".join(command))
    env = os.environ.copy()
    result = subprocess.run(command, text=True, capture_output=True, encoding="utf-8", errors="replace", env=env)
    if result.stdout:
        print(tail(result.stdout, 3000))
    if result.stderr:
        print(tail(result.stderr, 3000), file=sys.stderr)
    return StepResult(
        name=name,
        ok=result.returncode == 0,
        command=command,
        returncode=result.returncode,
        stdout=result.stdout,
        stderr=result.stderr,
    )


def require_last_ok(steps: list[StepResult]) -> None:
    if steps and not steps[-1].ok:
        raise SystemExit(f"Step failed: {steps[-1].name}")


def race_id_args_or_date(race_ids: list[str], target_date: date) -> list[str]:
    if race_ids:
        result: list[str] = []
        for race_id in race_ids:
            result.extend(["--race-id", race_id])
        return result
    return ["--start-date", target_date.isoformat(), "--end-date", target_date.isoformat()]


def list_race_ids(db_path: Path, ymd: str) -> list[str]:
    with sqlite3.connect(db_path) as connection:
        return [
            row[0]
            for row in connection.execute(
                """
                SELECT DISTINCT race_id
                  FROM racecard_entries
                 WHERE race_id LIKE ?
                 ORDER BY race_id
                """,
                [f"{ymd}%"],
            )
        ]


def count_odds_rows(db_path: Path, race_id: str) -> int:
    with sqlite3.connect(db_path) as connection:
        return int(
            connection.execute(
                "SELECT COUNT(*) FROM odds_snapshots WHERE race_id = ?",
                [race_id],
            ).fetchone()[0]
        )


def run_article_flow_for_race(
    *,
    args: argparse.Namespace,
    db_path: Path,
    score_run_id: str,
    ymd: str,
    race_id: str,
) -> RacePublishResult:
    character_run_id = f"{args.agent_id}_{ymd}_all_{race_id}"
    llm_output = PROJECT_ROOT / "docs" / "preview" / f"llm_index_character_save_{race_id}_{ymd}_all.json"
    article_json = PROJECT_ROOT / "docs" / "preview" / "structured_articles" / f"{race_id}_{args.agent_id}_structured_article.json"
    article_md = PROJECT_ROOT / "docs" / "preview" / "structured_articles" / f"{race_id}_{args.agent_id}_structured_article.md"

    steps = [
        (
            "llm_character",
            [
                sys.executable,
                str(PROJECT_ROOT / "scripts" / "run_llm_character_agent_v0.py"),
                "--db-path",
                str(db_path),
                "--source-prediction-run-id",
                score_run_id,
                "--race-id",
                race_id,
                "--prediction-run-id",
                character_run_id,
                "--character",
                "index",
                "--model",
                args.model,
                "--save",
                "--output-json",
                str(llm_output),
            ],
        ),
        (
            "structured_article",
            [
                sys.executable,
                str(PROJECT_ROOT / "scripts" / "build_structured_article_preview.py"),
                "--db-path",
                str(db_path),
                "--prediction-run-id",
                character_run_id,
                "--race-id",
                race_id,
                "--agent-id",
                args.agent_id,
                "--include-agent-id-in-filename",
            ],
        ),
    ]

    if args.mode == "prediction-wordpress":
        publish_command = [
            sys.executable,
            str(PROJECT_ROOT / "scripts" / "publish_race_prediction_to_wordpress.py"),
            "--config-path",
            args.wordpress_config_path,
            "--json-path",
            str(article_json),
            "--markdown-path",
            str(article_md),
            "--status",
            args.wp_status,
            "--race-status",
            args.race_status,
            "--update-existing",
        ]
        if args.skip_schema_check and not args.enforce_wp_schema:
            publish_command.append("--skip-schema-check")
        steps.append(("wordpress_publish", publish_command))

    for step_name, command in steps:
        step = run_step(f"{step_name}_{race_id}", command)
        if not step.ok:
            return RacePublishResult(
                race_id=race_id,
                ok=False,
                character_run_id=character_run_id,
                failed_step=step_name,
                error=tail(step.stderr or step.stdout),
            )
        if step_name == "wordpress_publish":
            try:
                payload = json.loads(step.stdout)
            except json.JSONDecodeError:
                payload = {}
            return RacePublishResult(
                race_id=race_id,
                ok=True,
                character_run_id=character_run_id,
                wordpress_post_id=None if payload.get("wordpress_post_id") is None else str(payload.get("wordpress_post_id")),
                wordpress_url=None if payload.get("wordpress_url") is None else str(payload.get("wordpress_url")),
            )

    return RacePublishResult(race_id=race_id, ok=True, character_run_id=character_run_id)


def verify_outputs(
    *,
    db_path: Path,
    ymd: str,
    race_ids: list[str],
    score_run_id: str,
    agent_id: str,
    expect_articles: bool,
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    expected_predictor = "\u91ce\u539f\u3057\u3059\u3046"
    with sqlite3.connect(db_path) as connection:
        connection.row_factory = sqlite3.Row
        racecard = dict(
            connection.execute(
                "SELECT COUNT(DISTINCT race_id) AS races, COUNT(*) AS entries FROM racecard_entries WHERE race_id LIKE ?",
                [f"{ymd}%"],
            ).fetchone()
        )
        odds = dict(
            connection.execute(
                "SELECT COUNT(DISTINCT race_id) AS races, COUNT(*) AS rows FROM odds_snapshots WHERE race_id LIKE ?",
                [f"{ymd}%"],
            ).fetchone()
        )
        score = dict(
            connection.execute(
                "SELECT COUNT(DISTINCT race_id) AS races, COUNT(*) AS rows FROM agent_scores WHERE prediction_run_id = ?",
                [score_run_id],
            ).fetchone()
        )
        llm = dict(
            connection.execute(
                """
                SELECT COUNT(DISTINCT race_id) AS races, COUNT(*) AS rows
                  FROM agent_predictions
                 WHERE prediction_run_id LIKE ?
                   AND agent_id = ?
                """,
                [f"{agent_id}_{ymd}_all_%", agent_id],
            ).fetchone()
        )

    article_count = 0
    if expect_articles:
        for race_id in race_ids:
            path = PROJECT_ROOT / "docs" / "preview" / "structured_articles" / f"{race_id}_{agent_id}_structured_article.json"
            if not path.exists():
                issues.append({"race_id": race_id, "issue": "article_json_missing"})
                continue
            article_count += 1
            payload = json.loads(path.read_text(encoding="utf-8-sig"))
            bad_numbers = [
                mark.get("horse_number")
                for mark in payload.get("marks", [])
                if not isinstance(mark.get("horse_number"), int) or int(mark.get("horse_number")) <= 0
            ]
            if bad_numbers:
                issues.append({"race_id": race_id, "issue": "bad_horse_numbers", "values": bad_numbers})
            if payload.get("predictor_name") != expected_predictor:
                issues.append({"race_id": race_id, "issue": "bad_predictor_name", "value": payload.get("predictor_name")})
            title = str(payload.get("title") or "")
            if title.startswith(f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:8]}"):
                issues.append({"race_id": race_id, "issue": "date_prefixed_title", "value": title})
            highlight = " ".join(str(payload.get("race_highlight") or "").split())
            if len(highlight) > 260 or "最終予想印" in highlight or "1. レース基本情報" in highlight:
                issues.append({"race_id": race_id, "issue": "bad_race_highlight", "value": highlight[:120]})

    if expect_articles:
        for race_id in race_ids:
            path = PROJECT_ROOT / "docs" / "preview" / "structured_articles" / f"{race_id}_{agent_id}_structured_article.json"
            if not path.exists():
                continue
            payload = json.loads(path.read_text(encoding="utf-8-sig"))
            entries_data = payload.get("entries_data")
            if not isinstance(entries_data, list) or not entries_data:
                issues.append({"race_id": race_id, "issue": "entries_data_missing_or_empty"})
                continue
            field_size = payload.get("field_size")
            if isinstance(field_size, int) and field_size > 0 and len(entries_data) != field_size:
                issues.append(
                    {
                        "race_id": race_id,
                        "issue": "entries_data_count_mismatch",
                        "entries_data_count": len(entries_data),
                        "field_size": field_size,
                    }
                )
            for entry in entries_data:
                if not isinstance(entry, dict):
                    issues.append({"race_id": race_id, "issue": "entries_data_bad_row_type"})
                    continue
                missing_entry_keys = [
                    key
                    for key in ["num", "name", "score_breakdown", "past_performances"]
                    if key not in entry
                ]
                if missing_entry_keys:
                    issues.append(
                        {
                            "race_id": race_id,
                            "issue": "entries_data_missing_keys",
                            "horse_number": entry.get("num"),
                            "missing": missing_entry_keys,
                        }
                    )
                if not isinstance(entry.get("past_performances"), list):
                    issues.append(
                        {
                            "race_id": race_id,
                            "issue": "entries_data_bad_past_performances",
                            "horse_number": entry.get("num"),
                        }
                    )

    return {
        "racecard": racecard,
        "odds": odds,
        "score": score,
        "llm": llm,
        "article_count": article_count,
        "issues": issues,
    }


def write_report(
    *,
    report_dir: Path,
    target_date: date,
    mode: str,
    race_ids: list[str],
    score_run_id: str,
    steps: list[StepResult],
    publish_results: list[RacePublishResult],
    verification: dict[str, Any],
    odds_failures: list[dict[str, Any]],
) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = report_dir / f"weekly_prediction_update_{target_date.strftime('%Y%m%d')}_{timestamp}.md"
    failed_steps = [step for step in steps if not step.ok]
    failed_publishes = [item for item in publish_results if not item.ok]
    lines = [
        f"# Weekly Prediction Update Report {target_date.isoformat()}",
        "",
        f"- generated_at: {datetime.now().isoformat(timespec='seconds')}",
        f"- mode: {mode}",
        f"- race_count: {len(race_ids)}",
        f"- score_run_id: `{score_run_id}`",
        "",
        "## Verification",
        "",
        "```json",
        json.dumps(verification, ensure_ascii=False, indent=2),
        "```",
        "",
        "## WordPress Posts",
        "",
    ]
    if publish_results:
        for item in publish_results:
            status = "OK" if item.ok else "FAIL"
            lines.append(f"- {item.race_id}: {status} post_id={item.wordpress_post_id or ''} url={item.wordpress_url or ''}")
    else:
        lines.append("- WordPress publish was not executed.")

    lines.extend(["", "## Failures", ""])
    if not failed_steps and not failed_publishes and not odds_failures and not verification["issues"]:
        lines.append("- none")
    for step in failed_steps:
        lines.append(f"- step `{step.name}` failed with returncode={step.returncode}")
        lines.append("")
        lines.append("```text")
        lines.append(tail(step.stderr or step.stdout, 2000))
        lines.append("```")
    for item in failed_publishes:
        lines.append(f"- race `{item.race_id}` failed at `{item.failed_step}`: {item.error}")
    for item in odds_failures:
        lines.append(f"- odds `{item['race_id']}` failed: {item['error']}")
    for item in verification["issues"]:
        lines.append(f"- verification issue: `{json.dumps(item, ensure_ascii=False)}`")

    lines.extend(
        [
            "",
            "## Known Notes",
            "",
            "- WordPress `_aikl_race_commentary` meta has known update/encoding issues; validate post content first.",
            "- `--skip-schema-check` is used by default unless `--enforce-wp-schema` is specified.",
            "- Realtime odds are snapshots at acquisition time, not final odds.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def tail(text: str, max_chars: int = 1000) -> str:
    text = text.strip()
    return text if len(text) <= max_chars else text[-max_chars:]


if __name__ == "__main__":
    main()
