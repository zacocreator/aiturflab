from __future__ import annotations

import base64
import json
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class WordPressConfig:
    base_url: str
    username: str
    application_password: str
    default_status: str = "draft"
    default_categories: list[int] | None = None
    default_tags: list[int] | None = None
    timeout_seconds: int = 60
    insecure_skip_tls_verify: bool = False
    rest_api_base_path: str = "/wp-json/wp/v2"


@dataclass(frozen=True)
class WordPressPostResult:
    post_id: str | None
    url: str | None
    status: str
    response: dict[str, Any]


class WordPressClient:
    def __init__(self, config: WordPressConfig) -> None:
        self._config = config

    def find_post_by_slug(self, *, post_type: str, slug: str) -> dict[str, Any] | None:
        path = self._config.rest_api_base_path.rstrip("/") + "/" + post_type.strip("/")
        separator = "&" if "?" in path else "?"
        response = self._request_json(
            path + separator + urllib.parse.urlencode({"slug": slug, "status": "any", "per_page": 1}),
            method="GET",
        )
        if not isinstance(response, list) or not response:
            return None
        first = response[0]
        return first if isinstance(first, dict) else None

    def create_post(
        self,
        *,
        title: str,
        content_markdown: str,
        status: str | None = None,
        slug: str | None = None,
        excerpt: str | None = None,
        categories: list[int] | None = None,
        tags: list[int] | None = None,
        post_type: str = "posts",
        meta: dict[str, Any] | None = None,
    ) -> WordPressPostResult:
        payload = build_wordpress_post_payload(
            title=title,
            content_markdown=content_markdown,
            status=status or self._config.default_status,
            slug=slug,
            excerpt=excerpt,
            categories=categories if categories is not None else self._config.default_categories,
            tags=tags if tags is not None else self._config.default_tags,
            meta=meta,
        )
        response = self._post_json(self._config.rest_api_base_path.rstrip("/") + "/" + post_type.strip("/"), payload)
        post_id = response.get("id")
        return WordPressPostResult(
            post_id=None if post_id is None else str(post_id),
            url=response.get("link") if isinstance(response.get("link"), str) else None,
            status=str(response.get("status") or payload["status"]),
            response=response,
        )

    def update_post(
        self,
        *,
        post_id: str,
        title: str,
        content_markdown: str,
        status: str | None = None,
        slug: str | None = None,
        excerpt: str | None = None,
        categories: list[int] | None = None,
        tags: list[int] | None = None,
        post_type: str = "posts",
        meta: dict[str, Any] | None = None,
    ) -> WordPressPostResult:
        payload = build_wordpress_post_payload(
            title=title,
            content_markdown=content_markdown,
            status=status or self._config.default_status,
            slug=slug,
            excerpt=excerpt,
            categories=categories if categories is not None else self._config.default_categories,
            tags=tags if tags is not None else self._config.default_tags,
            meta=meta,
        )
        response = self._post_json(
            self._config.rest_api_base_path.rstrip("/") + "/" + post_type.strip("/") + "/" + str(post_id),
            payload,
        )
        response_post_id = response.get("id")
        return WordPressPostResult(
            post_id=None if response_post_id is None else str(response_post_id),
            url=response.get("link") if isinstance(response.get("link"), str) else None,
            status=str(response.get("status") or payload["status"]),
            response=response,
        )

    def _post_json(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        parsed = self._request_json(path, method="POST", payload=payload)
        if not isinstance(parsed, dict):
            raise RuntimeError("WordPress API response was not an object.")
        return parsed

    def _request_json(self, path: str, *, method: str, payload: dict[str, Any] | None = None) -> Any:
        token = base64.b64encode(
            f"{self._config.username}:{self._config.application_password}".encode("utf-8")
        ).decode("ascii")
        data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            url=self._config.base_url.rstrip("/") + path,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Basic {token}",
            },
            method=method,
        )
        try:
            with urllib.request.urlopen(
                request,
                timeout=self._config.timeout_seconds,
                context=_ssl_context(self._config.insecure_skip_tls_verify),
            ) as response:
                raw = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"WordPress API failed: HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"WordPress API failed: {exc}") from exc

        parsed = json.loads(raw)
        return parsed


def build_wordpress_post_payload(
    *,
    title: str,
    content_markdown: str,
    status: str,
    slug: str | None = None,
    excerpt: str | None = None,
    categories: list[int] | None = None,
    tags: list[int] | None = None,
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "title": title,
        "content": markdown_to_wordpress_html(content_markdown),
        "status": status,
    }
    if slug:
        payload["slug"] = slug
    if excerpt:
        payload["excerpt"] = excerpt
    if categories:
        payload["categories"] = categories
    if tags:
        payload["tags"] = tags
    if meta:
        payload["meta"] = meta
    return payload


def markdown_to_wordpress_html(markdown: str) -> str:
    """Small MVP converter for predictable generated Markdown."""
    html_lines: list[str] = []
    list_open = False
    paragraph: list[str] = []

    def flush_paragraph() -> None:
        nonlocal paragraph
        if paragraph:
            html_lines.append(f"<p>{_inline_markdown(' '.join(paragraph))}</p>")
            paragraph = []

    def close_list() -> None:
        nonlocal list_open
        if list_open:
            html_lines.append("</ul>")
            list_open = False

    for raw_line in markdown.splitlines():
        line = raw_line.strip()
        if not line:
            flush_paragraph()
            close_list()
            continue
        if line.startswith("### "):
            flush_paragraph()
            close_list()
            html_lines.append(f"<h3>{_inline_markdown(line[4:])}</h3>")
            continue
        if line.startswith("## "):
            flush_paragraph()
            close_list()
            html_lines.append(f"<h2>{_inline_markdown(line[3:])}</h2>")
            continue
        if line.startswith("# "):
            flush_paragraph()
            close_list()
            html_lines.append(f"<h1>{_inline_markdown(line[2:])}</h1>")
            continue
        if line.startswith("- ") or line.startswith("* "):
            flush_paragraph()
            if not list_open:
                html_lines.append("<ul>")
                list_open = True
            html_lines.append(f"<li>{_inline_markdown(line[2:].strip())}</li>")
            continue
        paragraph.append(line)

    flush_paragraph()
    close_list()
    return "\n".join(html_lines)


def _inline_markdown(text: str) -> str:
    escaped = (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    return escaped


def _ssl_context(insecure_skip_tls_verify: bool = False) -> ssl.SSLContext:
    if insecure_skip_tls_verify:
        return ssl._create_unverified_context()
    try:
        import certifi  # type: ignore
    except ImportError:
        return ssl.create_default_context()
    return ssl.create_default_context(cafile=certifi.where())
