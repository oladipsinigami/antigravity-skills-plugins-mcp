#!/usr/bin/env python3
"""Zero-dependency stdio MCP server for Fish Audio (api.fish.audio).

Tools:
  fish_status          Verify API auth, report config/masked key, list owned voices, probe wallet credit
  fish_list_voices     Search/list Fish Audio voice models (public library or self-owned)
  fish_get_voice       Fetch metadata for a single voice model by ID
  fish_generate_voice  Synthesize speech via POST /v1/tts and save to disk
  fish_create_voice    Create a custom voice clone via multipart POST /model
  fish_delete_voice    Delete a user-owned voice model via DELETE /model/{voice_id}
"""
from __future__ import annotations

import datetime as dt
import json
import mimetypes
import os
import secrets
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SERVER_INFO = {"name": "fish-audio", "version": "1.0.0"}
USER_AGENT = "fish-audio-mcp/1.0"
DEFAULT_API_BASE = "https://api.fish.audio"
DEFAULT_MODEL = "s2.1-pro-free"
DEFAULT_VOICE_ID = "bb2e5483692e4c3ab49548882dbc7592"
DEFAULT_OUTPUT_DIR = r"C:\Users\USER\.gemini\antigravity\scratch\fish-audio-outputs"
VALID_FORMATS = {"mp3", "wav", "pcm", "opus"}
VALID_SORT_BY = {"score", "task_count", "created_at"}
VALID_VISIBILITY = {"private", "unlist", "public"}
VALID_LATENCY = {"normal", "balanced"}


def get_api_key() -> str:
    return os.environ.get("FISH_API_KEY", "").strip()


def get_api_base() -> str:
    return os.environ.get("FISH_API_BASE", DEFAULT_API_BASE).strip().rstrip("/")


def get_default_model() -> str:
    return os.environ.get("FISH_DEFAULT_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL


def get_default_voice_id() -> str:
    return os.environ.get("FISH_DEFAULT_VOICE_ID", DEFAULT_VOICE_ID).strip()


def get_output_dir() -> Path:
    return Path(os.environ.get("FISH_OUTPUT_DIR", DEFAULT_OUTPUT_DIR).strip() or DEFAULT_OUTPUT_DIR)


def mask_key(key: str) -> str:
    if not key:
        return "(not set)"
    if len(key) <= 4:
        return "***"
    return f"sk-fish-***{key[-4:]}"


def redact_secret(text: str) -> str:
    key = get_api_key()
    if key and key in text:
        return text.replace(key, mask_key(key))
    return text


def require_api_key() -> str:
    key = get_api_key()
    if not key:
        raise ValueError("FISH_API_KEY environment variable is not set.")
    return key


def auth_headers(extra: dict[str, str] | None = None) -> dict[str, str]:
    headers = {
        "Authorization": f"Bearer {require_api_key()}",
        "User-Agent": USER_AGENT,
    }
    if extra:
        headers.update(extra)
    return headers


def http_request(
    method: str,
    path: str,
    *,
    query: list[tuple[str, str]] | None = None,
    json_body: dict[str, Any] | None = None,
    raw_body: bytes | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 30,
) -> tuple[int, dict[str, str], bytes]:
    url = f"{get_api_base()}{path}"
    if query:
        url = f"{url}?{urllib.parse.urlencode(query)}"

    req_headers = auth_headers(headers)
    data: bytes | None = None
    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
    elif raw_body is not None:
        data = raw_body

    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, dict(resp.headers.items()), resp.read()
    except urllib.error.HTTPError as e:
        body_text = ""
        try:
            raw_err = e.read()
            body_text = raw_err.decode("utf-8", errors="replace").strip()
        except Exception:
            body_text = ""
        body_text = redact_secret(body_text)
        if len(body_text) > 1000:
            body_text = body_text[:1000] + "..."
        detail = f" - {body_text}" if body_text else ""
        raise RuntimeError(f"Fish Audio API HTTP {e.code} {e.reason} on {method} {path}{detail}") from None
    except urllib.error.URLError as e:
        raise RuntimeError(f"Fish Audio API network error on {method} {path}: {redact_secret(str(e.reason))}") from None


def http_json(
    method: str,
    path: str,
    *,
    query: list[tuple[str, str]] | None = None,
    json_body: dict[str, Any] | None = None,
    raw_body: bytes | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 30,
) -> Any:
    _, _, body = http_request(
        method,
        path,
        query=query,
        json_body=json_body,
        raw_body=raw_body,
        headers=headers,
        timeout=timeout,
    )
    if not body:
        return {}
    return json.loads(body.decode("utf-8", errors="replace"))


def summarize_voice(item: dict[str, Any]) -> dict[str, Any]:
    author = item.get("author")
    author_name = None
    if isinstance(author, dict):
        author_name = author.get("nickname") or author.get("name") or author.get("_id")
    elif isinstance(author, str):
        author_name = author

    desc = item.get("description") or ""
    if isinstance(desc, str) and len(desc) > 240:
        desc = desc[:240].rstrip() + "..."

    return {
        "id": item.get("_id") or item.get("id"),
        "title": item.get("title"),
        "description": desc,
        "languages": item.get("languages") or [],
        "tags": item.get("tags") or [],
        "state": item.get("state"),
        "visibility": item.get("visibility"),
        "task_count": item.get("task_count"),
        "author": author_name,
    }


def probe_audio(path: Path) -> dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return {}
    try:
        out = subprocess.check_output(
            [
                ffprobe,
                "-v",
                "error",
                "-print_format",
                "json",
                "-show_format",
                "-show_streams",
                str(path),
            ],
            stderr=subprocess.DEVNULL,
            timeout=15,
        )
        data = json.loads(out.decode("utf-8", errors="replace"))
        fmt = data.get("format") or {}
        streams = data.get("streams") or []
        audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), {})
        duration_raw = fmt.get("duration") or audio_stream.get("duration")
        sample_rate_raw = audio_stream.get("sample_rate")
        return {
            "duration_s": round(float(duration_raw), 3) if duration_raw is not None else None,
            "sample_rate": int(sample_rate_raw) if sample_rate_raw is not None else None,
            "channels": audio_stream.get("channels"),
            "codec": audio_stream.get("codec_name"),
        }
    except Exception:
        return {}


def build_multipart(
    fields: list[tuple[str, str]],
    files: list[tuple[str, str, str, bytes]],
) -> tuple[bytes, str]:
    boundary = f"----FishAudioMCP{secrets.token_hex(16)}"
    chunks: list[bytes] = []
    for name, value in fields:
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"))
        chunks.append(value.encode("utf-8"))
        chunks.append(b"\r\n")
    for field_name, filename, content_type, content in files:
        safe_filename = filename.replace('"', "_")
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(
            f'Content-Disposition: form-data; name="{field_name}"; filename="{safe_filename}"\r\n'.encode("utf-8")
        )
        chunks.append(f"Content-Type: {content_type}\r\n\r\n".encode("utf-8"))
        chunks.append(content)
        chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def tool_status() -> str:
    key = get_api_key()
    result: dict[str, Any] = {
        "api_key_set": bool(key),
        "api_key_masked": mask_key(key),
        "api_base": get_api_base(),
        "default_model": get_default_model(),
        "default_voice_id": get_default_voice_id() or None,
        "output_dir": str(get_output_dir()),
        "ffprobe_available": bool(shutil.which("ffprobe")),
    }
    if not key:
        result["ok"] = False
        result["error"] = "FISH_API_KEY is not set."
        return json.dumps(result, indent=2)

    voices_data = http_json("GET", "/model", query=[("self", "true"), ("page_size", "20")])
    items = voices_data.get("items") or []
    result["ok"] = True
    result["auth_verified"] = True
    result["owned_voice_count"] = voices_data.get("total", len(items))
    result["owned_voices"] = [
        {
            "id": v.get("_id") or v.get("id"),
            "title": v.get("title"),
            "state": v.get("state"),
            "tags": v.get("tags") or [],
        }
        for v in items
    ]

    try:
        wallet = http_json("GET", "/wallet/self/api-credit", timeout=15)
        result["wallet_credit"] = wallet
    except RuntimeError as e:
        msg = str(e)
        if "HTTP 403" in msg:
            result["wallet_credit"] = "unavailable (HTTP 403 for this key scope)"
        else:
            result["wallet_credit"] = f"unavailable ({msg})"

    return json.dumps(result, indent=2, ensure_ascii=False)


def tool_list_voices(args: dict[str, Any]) -> str:
    page_size = max(1, min(100, int(args.get("page_size", 15))))
    page_number = max(1, int(args.get("page_number", 1)))
    query_params: list[tuple[str, str]] = [
        ("page_size", str(page_size)),
        ("page_number", str(page_number)),
    ]

    title = args.get("query")
    if isinstance(title, str) and title.strip():
        query_params.append(("title", title.strip()))

    if args.get("self_only"):
        query_params.append(("self", "true"))

    sort_by = args.get("sort_by")
    if isinstance(sort_by, str) and sort_by.strip():
        sb = sort_by.strip()
        if sb not in VALID_SORT_BY:
            raise ValueError(f"Invalid sort_by '{sb}'. Must be one of: {sorted(VALID_SORT_BY)}")
        query_params.append(("sort_by", sb))

    languages = args.get("languages")
    if isinstance(languages, list):
        for lang in languages:
            if isinstance(lang, str) and lang.strip():
                query_params.append(("language", lang.strip()))
    elif isinstance(languages, str) and languages.strip():
        query_params.append(("language", languages.strip()))

    tags = args.get("tags")
    if isinstance(tags, list):
        for tag in tags:
            if isinstance(tag, str) and tag.strip():
                query_params.append(("tag", tag.strip()))
    elif isinstance(tags, str) and tags.strip():
        query_params.append(("tag", tags.strip()))

    data = http_json("GET", "/model", query=query_params)
    items = [summarize_voice(item) for item in (data.get("items") or []) if isinstance(item, dict)]
    return json.dumps(
        {
            "total": data.get("total", len(items)),
            "page_number": page_number,
            "page_size": page_size,
            "count": len(items),
            "items": items,
        },
        indent=2,
        ensure_ascii=False,
    )


def tool_get_voice(args: dict[str, Any]) -> str:
    voice_id = str(args.get("voice_id") or "").strip()
    if not voice_id:
        raise ValueError("voice_id is required.")
    encoded_id = urllib.parse.quote(voice_id, safe="")
    data = http_json("GET", f"/model/{encoded_id}")
    return json.dumps(data, indent=2, ensure_ascii=False)


def tool_generate_voice(args: dict[str, Any]) -> str:
    text = args.get("text")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("text is required and must be a non-empty string.")

    raw_output_path = args.get("output_path")
    output_path: Path | None = None
    if isinstance(raw_output_path, str) and raw_output_path.strip():
        output_path = Path(raw_output_path.strip())

    raw_format = args.get("format")
    if isinstance(raw_format, str) and raw_format.strip():
        fmt = raw_format.strip().lower()
        if fmt not in VALID_FORMATS:
            raise ValueError(f"Invalid format '{fmt}'. Must be one of: {sorted(VALID_FORMATS)}")
    elif output_path is not None and output_path.suffix.lower().lstrip(".") in VALID_FORMATS:
        fmt = output_path.suffix.lower().lstrip(".")
    else:
        fmt = "mp3"

    if output_path is None:
        stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = get_output_dir() / f"fish_{stamp}_{secrets.token_hex(3)}.{fmt}"

    model = str(args.get("model") or get_default_model()).strip() or get_default_model()
    reference_id = args.get("reference_id")
    if isinstance(reference_id, str) and reference_id.strip():
        raw_ref = reference_id.strip()
        ref_id_str = None if raw_ref.lower() == "default" else raw_ref
    else:
        default_vid = get_default_voice_id()
        ref_id_str = default_vid or None

    payload: dict[str, Any] = {
        "text": text,
        "format": fmt,
        "normalize": bool(args.get("normalize", True)),
    }
    if ref_id_str:
        payload["reference_id"] = ref_id_str

    prosody: dict[str, float] = {}
    if args.get("speed") is not None:
        speed = float(args["speed"])
        if not (0.5 <= speed <= 2.0):
            raise ValueError("speed must be between 0.5 and 2.0.")
        prosody["speed"] = speed
    if args.get("volume") is not None:
        volume = float(args["volume"])
        if not (-20.0 <= volume <= 20.0):
            raise ValueError("volume must be between -20 and 20.")
        prosody["volume"] = volume
    if prosody:
        payload["prosody"] = prosody

    if args.get("mp3_bitrate") is not None:
        bitrate = int(args["mp3_bitrate"])
        if bitrate not in {64, 128, 192}:
            raise ValueError("mp3_bitrate must be one of 64, 128, or 192.")
        payload["mp3_bitrate"] = bitrate

    if args.get("sample_rate") is not None:
        payload["sample_rate"] = int(args["sample_rate"])

    if args.get("chunk_length") is not None:
        chunk_length = int(args["chunk_length"])
        if not (100 <= chunk_length <= 300):
            raise ValueError("chunk_length must be between 100 and 300.")
        payload["chunk_length"] = chunk_length

    if args.get("latency") is not None:
        latency = str(args["latency"]).strip().lower()
        if latency not in VALID_LATENCY:
            raise ValueError(f"Invalid latency '{latency}'. Must be one of: {sorted(VALID_LATENCY)}")
        payload["latency"] = latency

    if args.get("temperature") is not None:
        temperature = float(args["temperature"])
        if not (0.0 <= temperature <= 1.0):
            raise ValueError("temperature must be between 0.0 and 1.0.")
        payload["temperature"] = temperature

    if args.get("top_p") is not None:
        top_p = float(args["top_p"])
        if not (0.0 <= top_p <= 1.0):
            raise ValueError("top_p must be between 0.0 and 1.0.")
        payload["top_p"] = top_p

    _, _, audio_bytes = http_request(
        "POST",
        "/v1/tts",
        json_body=payload,
        headers={"model": model, "Content-Type": "application/json"},
        timeout=120,
    )
    if not audio_bytes:
        raise RuntimeError("Fish Audio API returned empty audio bytes.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(audio_bytes)

    probe = probe_audio(output_path)
    result = {
        "ok": True,
        "output_path": str(output_path.resolve()),
        "format": fmt,
        "model": model,
        "reference_id": ref_id_str,
        "size_bytes": len(audio_bytes),
        "duration_s": probe.get("duration_s"),
        "sample_rate": probe.get("sample_rate"),
        "channels": probe.get("channels"),
        "codec": probe.get("codec"),
    }
    return json.dumps(result, indent=2, ensure_ascii=False)


def tool_create_voice(args: dict[str, Any]) -> str:
    title = str(args.get("title") or "").strip()
    if not title:
        raise ValueError("title is required.")

    voice_files = args.get("voice_files")
    if not isinstance(voice_files, list) or not (1 <= len(voice_files) <= 20):
        raise ValueError("voice_files must be a list of 1 to 20 local audio file paths.")

    resolved_files: list[Path] = []
    for raw_p in voice_files:
        p = Path(str(raw_p).strip())
        if not p.is_file():
            raise FileNotFoundError(f"Voice sample file not found: {p}")
        resolved_files.append(p)

    visibility = str(args.get("visibility") or "private").strip().lower()
    if visibility not in VALID_VISIBILITY:
        raise ValueError(f"Invalid visibility '{visibility}'. Must be one of: {sorted(VALID_VISIBILITY)}")

    train_mode = str(args.get("train_mode") or "fast").strip()

    fields: list[tuple[str, str]] = [
        ("type", "tts"),
        ("title", title),
        ("train_mode", train_mode),
        ("visibility", visibility),
    ]

    description = args.get("description")
    if isinstance(description, str) and description.strip():
        fields.append(("description", description.strip()))

    texts = args.get("texts")
    if isinstance(texts, list):
        for t in texts:
            if isinstance(t, str):
                fields.append(("texts", t))

    tags = args.get("tags")
    if isinstance(tags, list):
        for tag in tags:
            if isinstance(tag, str) and tag.strip():
                fields.append(("tags", tag.strip()))

    if args.get("enhance_audio_quality") is not None:
        fields.append(("enhance_audio_quality", "true" if args["enhance_audio_quality"] else "false"))

    file_parts: list[tuple[str, str, str, bytes]] = []
    for p in resolved_files:
        ctype, _ = mimetypes.guess_type(str(p))
        file_parts.append(("voices", p.name, ctype or "application/octet-stream", p.read_bytes()))

    body, content_type = build_multipart(fields, file_parts)
    data = http_json(
        "POST",
        "/model",
        raw_body=body,
        headers={"Content-Type": content_type},
        timeout=120,
    )
    return json.dumps(
        {
            "ok": True,
            "id": data.get("_id") or data.get("id"),
            "title": data.get("title", title),
            "state": data.get("state"),
            "visibility": data.get("visibility", visibility),
        },
        indent=2,
        ensure_ascii=False,
    )


def tool_delete_voice(args: dict[str, Any]) -> str:
    voice_id = str(args.get("voice_id") or "").strip()
    if not voice_id:
        raise ValueError("voice_id is required.")
    encoded_id = urllib.parse.quote(voice_id, safe="")
    status, _, body = http_request("DELETE", f"/model/{encoded_id}", timeout=30)
    resp_text = redact_secret(body.decode("utf-8", errors="replace").strip()) if body else ""
    return json.dumps(
        {
            "ok": True,
            "deleted_voice_id": voice_id,
            "http_status": status,
            "response": resp_text or None,
        },
        indent=2,
        ensure_ascii=False,
    )


TOOLS: list[dict[str, Any]] = [
    {
        "name": "fish_status",
        "description": "Verify Fish Audio API authentication, report masked key and config, list your owned custom voices, and check wallet credit (gracefully handling HTTP 403 if the key lacks wallet scope).",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "fish_list_voices",
        "description": "Search and list Fish Audio voice models from the public library or only your own account.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search term matching voice title (and description/tags for public voices)."},
                "self_only": {"type": "boolean", "description": "If true, list only voices owned by your account (default: false)."},
                "page_size": {"type": "integer", "description": "Results per page (1-100, default: 15)."},
                "page_number": {"type": "integer", "description": "1-based page number (default: 1)."},
                "sort_by": {"type": "string", "enum": ["score", "task_count", "created_at"], "description": "Sort order."},
                "languages": {"type": "array", "items": {"type": "string"}, "description": "Filter by language codes, e.g. ['en']."},
                "tags": {"type": "array", "items": {"type": "string"}, "description": "Filter by tags, e.g. ['narration', 'deep']."},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "fish_get_voice",
        "description": "Get detailed metadata for a single Fish Audio voice model by its ID.",
        "inputSchema": {
            "type": "object",
            "required": ["voice_id"],
            "properties": {
                "voice_id": {"type": "string", "description": "The 32-character Fish Audio voice model ID."},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "fish_generate_voice",
        "description": "Generate speech audio from text via Fish Audio POST /v1/tts and save it to disk. Use format='wav' when handing off to Audacity/VST3 mastering.",
        "inputSchema": {
            "type": "object",
            "required": ["text"],
            "properties": {
                "text": {"type": "string", "description": "Text to synthesize. Models like s3-pro support inline direction tags (e.g. [whisper], [chuckle])."},
                "output_path": {"type": "string", "description": "Optional output file path. Defaults to FISH_OUTPUT_DIR/fish_<timestamp>_<hex>.<ext>."},
                "reference_id": {"type": "string", "description": "Optional 32-character voice model ID (defaults to FISH_DEFAULT_VOICE_ID: 'bb2e5483692e4c3ab49548882dbc7592' — singami). Pass 'default' to use Fish's uncloned platform voice."},
                "model": {"type": "string", "description": "Model header (default: FISH_DEFAULT_MODEL / 's2.1-pro-free', free tier). Paid models when API credit is available: s3-pro, s2.1-pro, s2-pro, s1."},
                "format": {"type": "string", "enum": ["mp3", "wav", "pcm", "opus"], "description": "Audio format. Inferred from output_path extension if omitted, else 'mp3'."},
                "speed": {"type": "number", "description": "Speech speed multiplier (0.5 to 2.0) mapped to prosody.speed."},
                "volume": {"type": "number", "description": "Volume adjustment in dB (-20 to 20) mapped to prosody.volume."},
                "mp3_bitrate": {"type": "integer", "enum": [64, 128, 192], "description": "MP3 bitrate in kbps when format is mp3."},
                "sample_rate": {"type": "integer", "description": "Optional output sample rate in Hz (e.g. 44100 or 48000)."},
                "chunk_length": {"type": "integer", "description": "Text segmentation chunk length (100-300)."},
                "normalize": {"type": "boolean", "description": "Enable text normalization for numbers/dates/symbols (default: true)."},
                "latency": {"type": "string", "enum": ["normal", "balanced"], "description": "Latency profile."},
                "temperature": {"type": "number", "description": "Sampling temperature (0.0-1.0)."},
                "top_p": {"type": "number", "description": "Nucleus sampling top_p (0.0-1.0)."},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "fish_create_voice",
        "description": "Create a custom cloned TTS voice model on Fish Audio from 1-20 local reference audio files (multipart POST /model).",
        "inputSchema": {
            "type": "object",
            "required": ["title", "voice_files"],
            "properties": {
                "title": {"type": "string", "description": "Display name for the cloned voice model."},
                "voice_files": {"type": "array", "items": {"type": "string"}, "description": "1 to 20 local paths to clean reference audio samples."},
                "texts": {"type": "array", "items": {"type": "string"}, "description": "Optional transcripts matching voice_files."},
                "description": {"type": "string", "description": "Optional description for the voice model."},
                "visibility": {"type": "string", "enum": ["private", "unlist", "public"], "description": "Model visibility (default: 'private')."},
                "train_mode": {"type": "string", "description": "Training mode (default: 'fast')."},
                "tags": {"type": "array", "items": {"type": "string"}, "description": "Optional tags."},
                "enhance_audio_quality": {"type": "boolean", "description": "Optional audio enhancement toggle."},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "fish_delete_voice",
        "description": "Delete a user-owned Fish Audio voice model by its ID.",
        "inputSchema": {
            "type": "object",
            "required": ["voice_id"],
            "properties": {
                "voice_id": {"type": "string", "description": "The voice model ID to delete."},
            },
            "additionalProperties": False,
        },
    },
]


def call_tool(name: str, args: dict[str, Any] | None) -> tuple[bool, str]:
    a = args or {}
    if name == "fish_status":
        return True, tool_status()
    if name == "fish_list_voices":
        return True, tool_list_voices(a)
    if name == "fish_get_voice":
        return True, tool_get_voice(a)
    if name == "fish_generate_voice":
        return True, tool_generate_voice(a)
    if name == "fish_create_voice":
        return True, tool_create_voice(a)
    if name == "fish_delete_voice":
        return True, tool_delete_voice(a)
    return False, f"Unknown tool: {name}"


def send(msg: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main() -> None:
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError:
            continue
        mid = req.get("id")
        method = req.get("method")
        if method == "initialize":
            send({
                "jsonrpc": "2.0",
                "id": mid,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": SERVER_INFO,
                },
            })
        elif method == "notifications/initialized":
            continue
        elif method == "ping":
            send({"jsonrpc": "2.0", "id": mid, "result": {}})
        elif method == "tools/list":
            send({"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}})
        elif method == "tools/call":
            p = req.get("params") or {}
            try:
                ok, txt = call_tool(p.get("name", ""), p.get("arguments"))
                send({
                    "jsonrpc": "2.0",
                    "id": mid,
                    "result": {"content": [{"type": "text", "text": redact_secret(txt)}], "isError": not ok},
                })
            except Exception as e:
                send({
                    "jsonrpc": "2.0",
                    "id": mid,
                    "result": {"content": [{"type": "text", "text": f"Error: {redact_secret(str(e))}"}], "isError": True},
                })
        elif mid is not None:
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}})


if __name__ == "__main__":
    main()
