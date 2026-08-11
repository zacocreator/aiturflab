from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.publish_structured_article_to_wordpress import load_config
from src.articles.structured_markdown_writer import render_structured_article_markdown


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Rewrite structured article payload with Ollama.")
    parser.add_argument("--config-path", default=r"E:\keiba-media-platform\config\local.wordpress.json")
    parser.add_argument("--input-json", required=True)
    parser.add_argument("--output-json", required=True)
    parser.add_argument("--output-md", required=True)
    parser.add_argument("--model", default=None)
    parser.add_argument("--ollama-base-url", default=None)
    parser.add_argument("--temperature", type=float, default=0.2)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    config = load_config(args.config_path)
    ollama = config.get("Ollama") if isinstance(config.get("Ollama"), dict) else {}
    model = args.model or str(ollama.get("Model") or "llama3.1:8b")
    base_url = args.ollama_base_url or str(ollama.get("BaseUrl") or "http://localhost:11434")
    timeout_seconds = int(ollama.get("TimeoutSeconds") or 240)

    payload = json.loads(Path(args.input_json).read_text(encoding="utf-8-sig"))
    prompt = build_prompt(payload)
    rewritten = call_ollama(
        base_url=base_url,
        model=model,
        prompt=prompt,
        temperature=args.temperature,
        timeout_seconds=timeout_seconds,
    )
    updated = merge_payload(payload, parse_json_response(rewritten))

    Path(args.output_json).write_text(json.dumps(updated, ensure_ascii=False, indent=2), encoding="utf-8")
    Path(args.output_md).write_text(render_structured_article_markdown(updated), encoding="utf-8")
    print(
        json.dumps(
            {
                "model": model,
                "output_json": args.output_json,
                "output_md": args.output_md,
                "race_id": updated.get("race_id"),
                "confidence": updated.get("confidence"),
                "mark_count": len(updated.get("marks") or []),
                "bet_count": len(updated.get("bets") or []),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def build_prompt(payload: dict[str, Any]) -> str:
    compact = json.dumps(payload, ensure_ascii=False, indent=2)
    metadata = payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {}
    character_name = str(metadata.get("character_name") or metadata.get("agent_id") or "予想担当")
    character_profile = metadata.get("character_profile") if isinstance(metadata.get("character_profile"), dict) else {}
    character_block = json.dumps(
        {
            "character_name": character_name,
            "article_type": metadata.get("article_type"),
            "character_key": metadata.get("character_key"),
            "profile": character_profile,
        },
        ensure_ascii=False,
        indent=2,
    )
    return f"""あなたは競馬メディアの記事編集者です。
次の構造化JSONを、WordPressの競馬予想記事用に読みやすく整えてください。
このJSONはWordPressの keiba_prediction 投稿にも使われます。記事本文だけでなく、保存用メタ情報としても破綻しないようにしてください。

今回の記事キャラクター設定:
{character_block}

必ず守ること:
- 出力はJSONオブジェクトのみ。Markdown、説明文、コードフェンスは禁止。
- JSONのキー構造は維持する。
- race_id、race_date、racecourse、race_number、race_name、start_time、surface、distance、track_condition、field_sizeは変更しない。
- title、predictor_name、grade_badge、race_meta、race_date_iso、confidence_level、confidence_percent、entries_data、featured_image_promptは変更しない。
- marksのmark、horse_number、horse_nameは変更しない。
- betsのbet_type、selections、amountは変更しない。
- total_bet_amount、is_passは変更しない。
- entries_dataはWordPress側の出走馬カードに使うため、内容を変更しない。
- generation_contextがある場合は、target_reader、goal、angle、tone、must_include、avoidを記事編集方針として参照する。
- 入力データにない事実は追加しない。
- 入力にない格付け、クラス評価、能力ランク、状態断定は書かない。
- 「B級以上」「状態が良い」「突き抜ける」「高配当」「勝負になる」など、根拠が曖昧な表現は禁止。
- 「調教評価が高い」は入力に調教評価がある場合のみ使い、「状態が良い」と言い換えない。
- 買い目理由では「高配当を狙う」と断定せず、「相手候補として押さえる」程度にする。
- 的中保証、断定、過度な煽りはしない。
- 買い目は「実際に購入する想定」だが、参考オッズと直前オッズのズレには注意する。
- excerptに使われるrace_highlightは1〜3文で、レースの見どころとして自然に書く。
- contentに使われるsummaryは2〜4文で、予想の結論として自然に書く。
- markごとのreasonは1〜3文で、根拠と確認点を分かりやすく書く。
- confidence.reasonは1文で書く。
- キャラクター設定がある場合は、口調・信条・重視する予想軸を軽く反映する。
- ただし、キャラクター性を優先して入力データにない事実を追加してはいけない。
- キャラクター名を本文に無理に何度も出さない。
- キャラクターの癖や小物描写は、記事本文では原則使わない。使う場合も1箇所までにする。
- `nickname` がある場合でも、予想根拠ではふざけすぎず、専門担当としての説明を優先する。
- `catchphrase` は必要な場合のみ締めに軽く使う。毎回必ず使わなくてよい。
- marks[].score_breakdown がある場合は、総合スコアだけでなく、指数・展開・条件・血統・調教のどれが評価を押し上げたかを説明する。
- 「スコアが高いので本命」だけで終わらせず、どの専門スコアが強く、どこに注意点があるかを1〜3文で示す。
- `confidence`、`component_confidence`、`character_confidence`、`multi_agent_agreement`などの内部フィールド名は本文に出さない。必要な場合は「評価材料がそろっている」「複数の見方がかみ合う」「材料は薄め」など読者向け表現に置き換える。
- markごとのreasonは、数値の読み上げではなく、キャラクターが「なぜその馬を評価したか」を説明する文章にする。
- 「私はこの馬を1位、スコアxxで見ています」のような定型の開始を繰り返さない。必要なら「指数から入ると中心に置きやすい」「相手候補として拾いたい」のように自然に言い換える。
- 指数担当キャラの場合は、指数を主軸にしつつ、展開・条件・血統・調教が同じ方向を向いているか、または割り引き材料になっているかを説明する。
- 血統・展開・条件・調教担当キャラの場合も、自分の専門スコアだけで断定せず、他スコアとの関係を一言添える。
- 文章に個性を出す場合も、語尾や比喩を少し混ぜる程度に留め、予想根拠の明瞭さを優先する。
- score_breakdownにない数値は作らない。

整える対象:
- race_highlight
- summary
- marks[].reason
- bets[].reason
- confidence.reason
- pass_reason

入力JSON:
{compact}
"""


def call_ollama(
    *,
    base_url: str,
    model: str,
    prompt: str,
    temperature: float,
    timeout_seconds: int,
) -> str:
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": temperature},
    }
    request = urllib.request.Request(
        url=base_url.rstrip("/") + "/api/generate",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Ollama request failed: {exc}") from exc
    parsed = json.loads(raw)
    text = parsed.get("response")
    if not isinstance(text, str) or not text.strip():
        raise RuntimeError("Ollama response did not include generated text.")
    return text.strip()


def parse_json_response(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", cleaned, flags=re.DOTALL)
    if fenced:
        cleaned = fenced.group(1).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end >= start:
        cleaned = cleaned[start : end + 1]
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise RuntimeError("Ollama JSON response was not an object.")
    return parsed


def merge_payload(original: dict[str, Any], rewritten: dict[str, Any]) -> dict[str, Any]:
    protected = {
        "race_id",
        "race_date",
        "racecourse",
        "race_number",
        "race_name",
        "start_time",
        "surface",
        "distance",
        "track_condition",
        "field_size",
        "total_bet_amount",
        "is_pass",
        "metadata",
    }
    result = dict(original)
    for key, value in rewritten.items():
        if key not in protected:
            result[key] = value

    result["marks"] = merge_marks(original.get("marks") or [], rewritten.get("marks") or [])
    result["bets"] = merge_bets(original.get("bets") or [], rewritten.get("bets") or [])
    result["confidence"] = merge_confidence(original.get("confidence") or {}, rewritten.get("confidence") or {})
    return result


def merge_marks(original: list[dict[str, Any]], rewritten: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for index, item in enumerate(original):
        new_item = dict(item)
        if index < len(rewritten) and isinstance(rewritten[index], dict):
            if rewritten[index].get("reason"):
                new_item["reason"] = str(rewritten[index]["reason"])
        result.append(new_item)
    return result


def merge_bets(original: list[dict[str, Any]], rewritten: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for index, item in enumerate(original):
        new_item = dict(item)
        if index < len(rewritten) and isinstance(rewritten[index], dict):
            if rewritten[index].get("reason"):
                new_item["reason"] = str(rewritten[index]["reason"])
        result.append(new_item)
    return result


def merge_confidence(original: dict[str, Any], rewritten: dict[str, Any]) -> dict[str, Any]:
    result = dict(original)
    if isinstance(rewritten, dict) and rewritten.get("reason"):
        result["reason"] = str(rewritten["reason"])
    return result


if __name__ == "__main__":
    main()
