from __future__ import annotations

import argparse
import json
import sqlite3
from typing import Any


RUN_TYPES = ("prediction", "article", "validation", "cms", "all")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="List saved prediction/article/validation runs.")
    parser.add_argument(
        "--db-path",
        default=r"E:\jravan\jravan_mvp_2016_2026_07_08_race_difn_timeindex.db",
        help="SQLite database path",
    )
    parser.add_argument(
        "--type",
        choices=RUN_TYPES,
        default="all",
        help="Run type to list",
    )
    parser.add_argument(
        "--latest",
        action="store_true",
        help="Show only the latest run. When --type all, show the latest run for each type.",
    )
    parser.add_argument("--limit", type=int, default=10, help="Maximum rows per type")
    parser.add_argument("--status", default=None, help="Filter by status")
    parser.add_argument("--race-id", default=None, help="Filter by race_id when available")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    conn = sqlite3.connect(args.db_path)
    conn.row_factory = sqlite3.Row
    try:
        rows = list_runs(
            conn=conn,
            run_type=args.type,
            latest=args.latest,
            limit=args.limit,
            status=args.status,
            race_id=args.race_id,
        )
        if args.json:
            print(json.dumps(rows, ensure_ascii=False, indent=2))
        else:
            print(render_table(rows))
    finally:
        conn.close()


def list_runs(
    *,
    conn: sqlite3.Connection,
    run_type: str,
    latest: bool,
    limit: int,
    status: str | None,
    race_id: str | None,
) -> list[dict[str, Any]]:
    selected_types = ("prediction", "article", "validation", "cms") if run_type == "all" else (run_type,)
    all_rows: list[dict[str, Any]] = []
    for current_type in selected_types:
        type_rows = fetch_runs_by_type(
            conn=conn,
            run_type=current_type,
            latest=latest,
            limit=limit,
            status=status,
            race_id=race_id,
        )
        all_rows.extend(type_rows)

    if run_type == "all":
        all_rows.sort(key=lambda row: (row["created_at"] or "", row["run_type"]), reverse=True)
    return all_rows


def fetch_runs_by_type(
    *,
    conn: sqlite3.Connection,
    run_type: str,
    latest: bool,
    limit: int,
    status: str | None,
    race_id: str | None,
) -> list[dict[str, Any]]:
    if run_type == "prediction":
        return fetch_prediction_runs(conn, latest=latest, limit=limit, status=status, race_id=race_id)
    if run_type == "article":
        return fetch_article_runs(conn, latest=latest, limit=limit, status=status, race_id=race_id)
    if run_type == "validation":
        return fetch_validation_runs(conn, latest=latest, limit=limit, status=status)
    if run_type == "cms":
        return fetch_cms_posts(conn, latest=latest, limit=limit, status=status, race_id=race_id)
    raise ValueError(f"Unsupported run type: {run_type}")


def fetch_prediction_runs(
    conn: sqlite3.Connection,
    *,
    latest: bool,
    limit: int,
    status: str | None,
    race_id: str | None,
) -> list[dict[str, Any]]:
    where_clauses: list[str] = []
    params: list[Any] = []
    if status:
        where_clauses.append("status = ?")
        params.append(status)
    if race_id:
        where_clauses.append("race_id = ?")
        params.append(race_id)

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    limit_sql = "LIMIT 1" if latest else "LIMIT ?"
    if not latest:
        params.append(limit)

    sql = f"""
        SELECT
          'prediction' AS run_type,
          prediction_run_id AS run_id,
          race_id,
          race_id AS target_info,
          NULL AS prediction_run_id,
          status,
          prediction_version AS version,
          feature_version,
          run_mode,
          created_at,
          started_at,
          finished_at,
          error_message
        FROM prediction_runs
        {where_sql}
        ORDER BY created_at DESC
        {limit_sql}
    """
    return [dict(row) for row in conn.execute(sql, params).fetchall()]


def fetch_article_runs(
    conn: sqlite3.Connection,
    *,
    latest: bool,
    limit: int,
    status: str | None,
    race_id: str | None,
) -> list[dict[str, Any]]:
    where_clauses: list[str] = []
    params: list[Any] = []
    if status:
        where_clauses.append("status = ?")
        params.append(status)
    if race_id:
        where_clauses.append("race_id = ?")
        params.append(race_id)

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    limit_sql = "LIMIT 1" if latest else "LIMIT ?"
    if not latest:
        params.append(limit)

    sql = f"""
        SELECT
          'article' AS run_type,
          article_generation_run_id AS run_id,
          race_id,
          race_id AS target_info,
          prediction_run_id,
          status,
          article_version AS version,
          source_prediction_version,
          source_feature_version,
          run_mode,
          created_at,
          started_at,
          finished_at,
          error_message
        FROM article_generation_runs
        {where_sql}
        ORDER BY created_at DESC
        {limit_sql}
    """
    return [dict(row) for row in conn.execute(sql, params).fetchall()]


def fetch_validation_runs(
    conn: sqlite3.Connection,
    *,
    latest: bool,
    limit: int,
    status: str | None,
) -> list[dict[str, Any]]:
    where_clauses: list[str] = []
    params: list[Any] = []
    if status:
        where_clauses.append("vr.status = ?")
        params.append(status)

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    limit_sql = "LIMIT 1" if latest else "LIMIT ?"
    if not latest:
        params.append(limit)

    sql = f"""
        SELECT
          'validation' AS run_type,
          vr.validation_run_id AS run_id,
          NULL AS race_id,
          (
            SELECT COUNT(*)
            FROM validation_race_results vrr
            WHERE vrr.validation_run_id = vr.validation_run_id
          ) || ' races' AS target_info,
          vr.prediction_run_id,
          vr.status,
          vr.validation_version AS version,
          vr.target_prediction_version,
          vr.target_feature_version,
          vr.run_mode,
          vr.created_at,
          vr.started_at,
          vr.finished_at,
          vr.error_message
        FROM validation_runs vr
        {where_sql}
        ORDER BY vr.created_at DESC
        {limit_sql}
    """
    return [dict(row) for row in conn.execute(sql, params).fetchall()]


def fetch_cms_posts(
    conn: sqlite3.Connection,
    *,
    latest: bool,
    limit: int,
    status: str | None,
    race_id: str | None,
) -> list[dict[str, Any]]:
    where_clauses: list[str] = []
    params: list[Any] = []
    if status:
        where_clauses.append("acp.cms_status = ?")
        params.append(status)
    if race_id:
        where_clauses.append("a.race_id = ?")
        params.append(race_id)

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    limit_sql = "LIMIT 1" if latest else "LIMIT ?"
    if not latest:
        params.append(limit)

    sql = f"""
        SELECT
          'cms' AS run_type,
          acp.article_cms_post_id AS run_id,
          a.race_id,
          acp.cms_provider || ':' || COALESCE(acp.cms_post_id, '-') AS target_info,
          a.prediction_run_id,
          acp.cms_status AS status,
          a.article_version AS version,
          NULL AS feature_version,
          'wordpress_publish' AS run_mode,
          acp.created_at,
          NULL AS started_at,
          acp.updated_at AS finished_at,
          acp.error_message,
          acp.cms_post_id,
          acp.cms_url
        FROM article_cms_posts acp
        INNER JOIN articles a
          ON a.article_id = acp.article_id
        {where_sql}
        ORDER BY acp.created_at DESC
        {limit_sql}
    """
    return [dict(row) for row in conn.execute(sql, params).fetchall()]


def render_table(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "No runs found."

    headers = [
        "run_type",
        "run_id",
        "race_id",
        "target_info",
        "prediction_run_id",
        "status",
        "version",
        "created_at",
        "started_at",
        "finished_at",
        "error_message",
        "cms_post_id",
        "cms_url",
    ]
    widths = {header: len(header) for header in headers}
    for row in rows:
        for header in headers:
            widths[header] = max(widths[header], len(stringify(row.get(header))))

    lines = []
    header_line = " | ".join(header.ljust(widths[header]) for header in headers)
    separator_line = "-+-".join("-" * widths[header] for header in headers)
    lines.append(header_line)
    lines.append(separator_line)
    for row in rows:
        lines.append(" | ".join(stringify(row.get(header)).ljust(widths[header]) for header in headers))
    return "\n".join(lines)


def stringify(value: object) -> str:
    if value is None:
        return ""
    return str(value)


if __name__ == "__main__":
    main()
