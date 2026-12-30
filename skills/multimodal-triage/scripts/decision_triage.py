#!/usr/bin/env python3
"""Bulk multimodal triage runner for documentary studio candidates and QC frames.

Pure Python 3.12 standard library only (zero external dependencies).
Supports:
  - Input: .json list, .csv table, or directory of .png/.jpg/.jpeg/.webp frames
  - Modes: 'generate' (default: gemini-2.5-flash-lite structured JSON)
           'decisions' (Gemini Decisions API payload format for gemini-decision-2)
  - --dry-run: validates inputs, rubric, and generated payloads without network/API key
"""

from __future__ import annotations

import argparse
import base64
import concurrent.futures
import csv
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
VALID_TYPES = {"bool", "score", "choice"}


def load_rubric(rubric_arg: str) -> dict[str, Any]:
    path = Path(rubric_arg)
    if path.exists() and path.is_file():
        data = json.loads(path.read_text(encoding="utf-8"))
    else:
        data = json.loads(rubric_arg)

    if not isinstance(data, dict) or "criteria" not in data:
        raise ValueError("Rubric JSON must be an object containing a 'criteria' array.")
    criteria = data["criteria"]
    if not isinstance(criteria, list) or not criteria:
        raise ValueError("Rubric 'criteria' must be a non-empty list.")

    for idx, c in enumerate(criteria):
        if not isinstance(c, dict):
            raise ValueError(f"Criterion #{idx} must be an object.")
        for field in ("id", "question", "type"):
            if field not in c or not str(c[field]).strip():
                raise ValueError(f"Criterion #{idx} missing required field '{field}'.")
        ctype = str(c["type"]).strip().lower()
        if ctype not in VALID_TYPES:
            raise ValueError(f"Criterion '{c['id']}' has invalid type '{ctype}' (expected bool|score|choice).")
        if ctype == "choice" and (not isinstance(c.get("choices"), list) or len(c["choices"]) < 2):
            raise ValueError(f"Choice criterion '{c['id']}' requires a 'choices' list with >=2 items.")
        c["type"] = ctype
        c["weight"] = float(c.get("weight", 1.0))
    return data


def load_candidates(input_path: Path) -> list[dict[str, Any]]:
    if not input_path.exists():
        raise FileNotFoundError(f"Input path does not exist: {input_path}")

    if input_path.is_dir():
        files = sorted(
            p for p in input_path.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTS
        )
        return [
            {
                "id": p.stem,
                "kind": "image",
                "path": str(p),
                "relative_path": str(p.relative_to(input_path)),
                "size_bytes": p.stat().st_size,
            }
            for p in files
        ]

    suffix = input_path.suffix.lower()
    if suffix == ".json":
        raw = json.loads(input_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            for key in ("items", "candidates", "rows", "data"):
                if isinstance(raw.get(key), list):
                    raw = raw[key]
                    break
        if not isinstance(raw, list):
            raise ValueError("JSON input must be a list of candidate objects (or wrap one under items/candidates/rows/data).")
        items = []
        for idx, row in enumerate(raw):
            item = dict(row) if isinstance(row, dict) else {"value": row}
            item.setdefault("id", str(idx + 1))
            item.setdefault("kind", "record")
            items.append(item)
        return items

    if suffix == ".csv":
        with input_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            items = []
            for idx, row in enumerate(reader, start=1):
                item = dict(row)
                item.setdefault("id", row.get("id") or f"row_{idx}")
                item.setdefault("kind", "record")
                items.append(item)
            return items

    raise ValueError(f"Unsupported input type: {input_path} (expected directory of images, .json, or .csv).")


def encode_image_part(image_path: Path) -> dict[str, Any]:
    mime, _ = mimetypes.guess_type(str(image_path))
    mime = mime or "image/png"
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return {"inline_data": {"mime_type": mime, "data": b64}}


def build_prompt_text(item: dict[str, Any], rubric: dict[str, Any]) -> str:
    summary = {k: v for k, v in item.items() if k != "inline_data"}
    lines = [
        "Evaluate the candidate strictly against each rubric criterion.",
        "Return ONLY valid JSON matching: {\"answers\": {<id>: <bool|1-10 number|choice string>}, \"notes\": \"<short reason>\"}.",
        f"Candidate metadata: {json.dumps(summary, ensure_ascii=False)}",
        "Criteria:",
    ]
    for c in rubric["criteria"]:
        extra = f" choices={c['choices']}" if c["type"] == "choice" else (" range=1..10" if c["type"] == "score" else " bool=true|false")
        lines.append(f"- {c['id']} ({c['type']},{extra}): {c['question']}")
    return "\n".join(lines)


def build_payload(item: dict[str, Any], rubric: dict[str, Any], mode: str, model: str) -> dict[str, Any]:
    prompt_text = build_prompt_text(item, rubric)
    if mode == "decisions":
        input_parts: list[dict[str, Any]] = [
            {"type": "text", "text": json.dumps({k: v for k, v in item.items()}, ensure_ascii=False)}
        ]
        if item.get("kind") == "image" and item.get("path"):
            p = Path(item["path"])
            mime, _ = mimetypes.guess_type(str(p))
            input_parts.append(
                {
                    "type": "image",
                    "mime_type": mime or "image/png",
                    "data": base64.b64encode(p.read_bytes()).decode("ascii"),
                }
            )
        questions = []
        for c in rubric["criteria"]:
            q: dict[str, Any] = {"id": c["id"], "type": c["type"], "question": c["question"]}
            if c["type"] == "choice":
                q["choices"] = c["choices"]
            questions.append(q)
        return {"model": model, "input": input_parts, "questions": questions}

    parts: list[dict[str, Any]] = [{"text": prompt_text}]
    if item.get("kind") == "image" and item.get("path"):
        parts.append(encode_image_part(Path(item["path"])))
    return {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "temperature": 0.0,
            "responseMimeType": "application/json",
        },
    }


def post_json(url: str, payload: dict[str, Any], api_key: str, timeout: int = 60) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def compute_weighted_score(answers: dict[str, Any], rubric: dict[str, Any]) -> float:
    total_weight = sum(c["weight"] for c in rubric["criteria"]) or 1.0
    weighted = 0.0
    for c in rubric["criteria"]:
        val = answers.get(c["id"])
        w = c["weight"]
        if c["type"] == "bool":
            norm = 1.0 if (val is True or str(val).lower() == "true") else 0.0
        elif c["type"] == "score":
            try:
                num = float(val)
                norm = max(0.0, min(1.0, num / 10.0))
            except (TypeError, ValueError):
                norm = 0.0
        else:
            choices = c.get("choices", [])
            norm = 1.0 if (val in choices and choices.index(val) == 0) else 0.5 if val in choices else 0.0
        weighted += norm * w
    return round((weighted / total_weight) * 10.0, 3)


def evaluate_one(
    item: dict[str, Any],
    rubric: dict[str, Any],
    mode: str,
    model: str,
    api_key: str,
) -> dict[str, Any]:
    payload = build_payload(item, rubric, mode, model)
    base = "https://generativelanguage.googleapis.com/v1beta"
    url = f"{base}/decisions" if mode == "decisions" else f"{base}/models/{model}:generateContent"

    try:
        response = post_json(url, payload, api_key)
        if mode == "decisions":
            answers = response.get("answers", {})
            notes = response.get("notes", "")
        else:
            text = (
                response.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "{}")
            )
            parsed = json.loads(text)
            answers = parsed.get("answers", {})
            notes = parsed.get("notes", "")
        score = compute_weighted_score(answers, rubric)
        rights_flag = "OK"
        if "rights_clear" in answers and not bool(answers["rights_clear"]):
            rights_flag = "DO NOT PUBLISH UNTIL CLEARED"
        return {
            "id": item.get("id"),
            "path": item.get("path"),
            "score": score,
            "rights_status": rights_flag,
            "answers": answers,
            "notes": notes,
        }
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")[:500]
        return {"id": item.get("id"), "path": item.get("path"), "error": f"HTTP {e.code}: {detail}", "score": 0.0}
    except Exception as e:
        return {"id": item.get("id"), "path": item.get("path"), "error": str(e), "score": 0.0}


def build_sample_dry_run_payload(item: dict[str, Any], rubric: dict[str, Any], mode: str, model: str) -> dict[str, Any]:
    payload = build_payload(item, rubric, mode, model)
    # Redact base64 bytes so dry-run output stays readable.
    if mode == "decisions":
        for part in payload.get("input", []):
            if part.get("type") == "image":
                part["data"] = f"<base64 omitted: {len(part['data'])} chars>"
    else:
        for content in payload.get("contents", []):
            for part in content.get("parts", []):
                if "inline_data" in part:
                    part["inline_data"]["data"] = f"<base64 omitted: {len(part['inline_data']['data'])} chars>"
    return payload


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Bulk-screen documentary candidates or rendered QC frames using Gemini."
    )
    parser.add_argument("--input", required=True, help="Path to .json, .csv, or directory of images.")
    parser.add_argument("--rubric", required=True, help="Path to rubric .json file or inline JSON string.")
    parser.add_argument("--out", default="", help="Output JSON report path (prints to stdout if omitted).")
    parser.add_argument("--top", type=int, default=8, help="Number of top winners to keep (default: 8).")
    parser.add_argument(
        "--model",
        default=os.environ.get("GEMINI_TRIAGE_MODEL", "gemini-2.5-flash-lite"),
        help="Model name (default: GEMINI_TRIAGE_MODEL or gemini-2.5-flash-lite).",
    )
    parser.add_argument(
        "--mode",
        choices=("generate", "decisions"),
        default="generate",
        help="API mode: 'generate' (structured JSON) or 'decisions' (gemini-decision-2 endpoint).",
    )
    parser.add_argument("--concurrency", type=int, default=8, help="Parallel request workers (default: 8).")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate input, rubric, and payload shape locally without calling the API or requiring GEMINI_API_KEY.",
    )
    return parser.parse_args()


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    args = parse_args()
    input_path = Path(args.input)
    rubric = load_rubric(args.rubric)
    candidates = load_candidates(input_path)

    if args.dry_run:
        sample = (
            build_sample_dry_run_payload(candidates[0], rubric, args.mode, args.model)
            if candidates
            else None
        )
        report = {
            "dry_run": True,
            "mode": args.mode,
            "model": args.model,
            "input": str(input_path),
            "candidate_count": len(candidates),
            "top": args.top,
            "rubric_name": rubric.get("name", "unnamed"),
            "criteria": [
                {"id": c["id"], "type": c["type"], "weight": c["weight"]} for c in rubric["criteria"]
            ],
            "detected_items": [c.get("relative_path") or c.get("id") for c in candidates],
            "sample_payload": sample,
        }
        output_text = json.dumps(report, indent=2, ensure_ascii=False)
        if args.out:
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(output_text, encoding="utf-8")
        print(output_text)
        return 0

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("ERROR: GEMINI_API_KEY environment variable is not set. Use --dry-run to validate locally.", file=sys.stderr)
        return 2

    if not candidates:
        print(json.dumps({"results": [], "winners": [], "note": "No candidates found."}))
        return 0

    results: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool:
        futs = [pool.submit(evaluate_one, item, rubric, args.mode, args.model, api_key) for item in candidates]
        for fut in concurrent.futures.as_completed(futs):
            results.append(fut.result())

    results.sort(key=lambda r: r.get("score", 0.0), reverse=True)
    winners = [r for r in results if "error" not in r][: max(0, args.top)]
    report = {
        "dry_run": False,
        "mode": args.mode,
        "model": args.model,
        "input": str(input_path),
        "total_evaluated": len(results),
        "top_k": args.top,
        "winners": winners,
        "all_results": results,
    }
    output_text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output_text, encoding="utf-8")
        print(f"Wrote triage report ({len(winners)} winners / {len(results)} total) to {out_path}")
    else:
        print(output_text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
