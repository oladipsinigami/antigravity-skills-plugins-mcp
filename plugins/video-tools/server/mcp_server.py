#!/usr/bin/env python3
"""Zero-dependency stdio MCP server exposing local Video Tools overlays & SFX globally.

Tools:
  vt_list_categories  list overlay packs & SFX categories with recommended blend modes
  vt_search_assets    token-scored search across overlays and studio WAV SFX
  vt_inspect_asset    probe dimensions, fps, codec, duration, and audio via ffprobe
  vt_stage_asset      copy or FFmpeg-trim/normalize an overlay or SFX into a project dir
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SERVER_INFO = {"name": "video-tools", "version": "1.0.0"}
DEFAULT_ROOT = r"C:\Users\USER\Downloads\Gemini_Documentary_Production_Studio_Handoff\Video tools"
OVERLAY_EXTS = {".mp4", ".mov", ".webm", ".mkv"}
SFX_EXTS = {".wav", ".mp3", ".flac", ".ogg", ".m4a"}
SKIP_NAMES = {".DS_Store"}

BLEND_DEFAULTS = [
    ("film-grain", {"mix_blend_mode": "soft-light", "opacity": "0.20–0.28", "note": "Unifies digital/archival/AI plates without muddying shadows."}),
    ("film grain", {"mix_blend_mode": "soft-light", "opacity": "0.20–0.28", "note": "Unifies digital/archival/AI plates without muddying shadows."}),
    ("fog", {"mix_blend_mode": "screen", "opacity": "0.20–0.30", "note": "Atmospheric mist drift; keep below text/HUD z-index."}),
    ("light-leaks", {"mix_blend_mode": "screen", "opacity": "0.40–0.65", "note": "Warm film-burn cut bridge (1.5–2.5s peak across transitions)."}),
    ("light leaks", {"mix_blend_mode": "screen", "opacity": "0.40–0.65", "note": "Warm film-burn cut bridge (1.5–2.5s peak across transitions)."}),
    ("scratched-film", {"mix_blend_mode": "screen", "opacity": "0.22–0.30", "note": "Vintage archival texture; never obscure fine map labels."}),
    ("scratched", {"mix_blend_mode": "screen", "opacity": "0.22–0.30", "note": "Vintage archival texture; never obscure fine map labels."}),
    ("camera lens", {"mix_blend_mode": "screen", "opacity": "0.40–0.55", "note": "Short optical flare accent on reveals or title cards."}),
    ("lens flare", {"mix_blend_mode": "screen", "opacity": "0.40–0.55", "note": "Short optical flare accent on reveals or title cards."}),
    ("hud", {"mix_blend_mode": "screen", "opacity": "0.25–0.40", "note": "Use Luma variant with screen blend behind radar/forensic graphics."}),
    ("digital-glitch", {"mix_blend_mode": "screen", "opacity": "0.35–0.60", "note": "Brief 0.3–0.8s burst only for radio/signal corruption beats."}),
    ("glitch", {"mix_blend_mode": "screen", "opacity": "0.35–0.60", "note": "Brief 0.3–0.8s burst only for radio/signal corruption beats."}),
    ("grunge", {"mix_blend_mode": "screen", "opacity": "0.85–1.00", "note": "Animated letter/number glyphs or background texture."}),
    ("enchanted-media-overlays-pack-01", {"mix_blend_mode": "screen", "opacity": "0.28–0.48", "note": "General stylized light/dust/leak accents."}),
]


def get_root() -> Path:
    raw = os.environ.get("VIDEO_TOOLS_ROOT", DEFAULT_ROOT).strip()
    return Path(raw)


def recommend_blend(rel_path: str) -> dict:
    low = rel_path.lower().replace("\\", "/")
    for key, val in BLEND_DEFAULTS:
        if key in low:
            return val
    return {"mix_blend_mode": "screen", "opacity": "0.25–0.45", "note": "Test blend over target frame and protect text contrast."}


def is_clean_file(p: Path) -> bool:
    if not p.is_file():
        return False
    if "__MACOSX" in p.parts:
        return False
    if p.name in SKIP_NAMES or p.name.startswith("._"):
        return False
    return True


def iter_library(root: Path) -> list[dict]:
    items: list[dict] = []
    ov_dir = root / "Overlays"
    if ov_dir.is_dir():
        for p in sorted(ov_dir.rglob("*")):
            if not is_clean_file(p) or p.suffix.lower() not in OVERLAY_EXTS:
                continue
            rel = p.relative_to(root)
            ov_rel = p.relative_to(ov_dir)
            cat = ov_rel.parts[0] if len(ov_rel.parts) > 1 else "Overlays"
            items.append({
                "kind": "overlay",
                "category": cat,
                "name": p.name,
                "rel_path": str(rel).replace("\\", "/"),
                "abs_path": str(p),
                "size_mb": round(p.stat().st_size / 1048576, 2),
                "recommended_blend": recommend_blend(str(rel)),
            })
    fx_dir = root / "FX sounds"
    if fx_dir.is_dir():
        for p in sorted(fx_dir.rglob("*")):
            if not is_clean_file(p) or p.suffix.lower() not in SFX_EXTS:
                continue
            rel = p.relative_to(root)
            fx_rel = p.relative_to(fx_dir)
            cat = fx_rel.parts[0] if len(fx_rel.parts) > 1 else "FX sounds"
            items.append({
                "kind": "sfx",
                "category": cat,
                "name": p.name,
                "rel_path": str(rel).replace("\\", "/"),
                "abs_path": str(p),
                "size_mb": round(p.stat().st_size / 1048576, 2),
            })
    return items


def resolve_asset_path(root: Path, raw_path: str) -> Path:
    root_res = root.resolve()
    cand = Path(raw_path)
    if not cand.is_absolute():
        cand = root_res / raw_path
    resolved = cand.resolve()
    if root_res not in resolved.parents and resolved != root_res:
        raise ValueError(f"Path is outside VIDEO_TOOLS_ROOT: {raw_path}")
    if not resolved.exists() or not resolved.is_file():
        raise FileNotFoundError(f"Asset not found: {resolved}")
    return resolved


def ffprobe_info(path: Path) -> dict:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration,size,bit_rate:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels",
            "-of",
            "json",
            str(path),
        ],
        text=True,
        timeout=25,
    )
    return json.loads(out)


def tool_list_categories() -> str:
    root = get_root()
    if not root.is_dir():
        return json.dumps({"ok": False, "error": f"VIDEO_TOOLS_ROOT not found: {root}"})
    items = iter_library(root)
    ov_counts: dict[str, dict] = {}
    sfx_counts: dict[str, int] = {}
    for it in items:
        if it["kind"] == "overlay":
            cat = it["category"]
            if cat not in ov_counts:
                ov_counts[cat] = {"count": 0, "recommended_blend": it["recommended_blend"]}
            ov_counts[cat]["count"] += 1
        else:
            cat = it["category"]
            sfx_counts[cat] = sfx_counts.get(cat, 0) + 1
    return json.dumps({
        "ok": True,
        "root": str(root),
        "total_overlays": sum(v["count"] for v in ov_counts.values()),
        "total_sfx": sum(sfx_counts.values()),
        "overlay_packs": ov_counts,
        "sfx_categories": sfx_counts,
    }, indent=2)


def tool_search_assets(args: dict) -> str:
    root = get_root()
    query = (args.get("query") or "").strip().lower()
    kind = (args.get("kind") or "all").strip().lower()
    category = (args.get("category") or "").strip().lower()
    limit = max(1, min(50, int(args.get("limit") or 20)))

    tokens = [t for t in re.split(r"[^a-z0-9]+", query) if t]
    items = iter_library(root)
    scored = []
    for it in items:
        if kind in ("overlay", "sfx") and it["kind"] != kind:
            continue
        if category and category not in it["category"].lower():
            continue
        hay_name = it["name"].lower()
        hay_rel = it["rel_path"].lower()
        if not tokens:
            score = 1
        else:
            score = 0
            for t in tokens:
                if t in hay_name:
                    score += 3
                elif t in hay_rel:
                    score += 1
            if score == 0:
                continue
        scored.append((score, it))

    scored.sort(key=lambda pair: (-pair[0], pair[1]["rel_path"]))
    results = [it for _, it in scored[:limit]]
    return json.dumps({
        "ok": True,
        "query": query,
        "kind": kind,
        "category": category or None,
        "matched": len(scored),
        "returned": len(results),
        "results": results,
    }, indent=2)


def tool_inspect_asset(args: dict) -> str:
    root = get_root()
    p = resolve_asset_path(root, args["path"])
    probe = ffprobe_info(p)
    streams = probe.get("streams") or []
    fmt = probe.get("format") or {}
    vstream = next((s for s in streams if s.get("codec_type") == "video"), None)
    astream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    info = {
        "ok": True,
        "abs_path": str(p),
        "rel_path": str(p.relative_to(root.resolve())).replace("\\", "/"),
        "size_mb": round(p.stat().st_size / 1048576, 2),
        "duration_s": round(float(fmt.get("duration") or 0), 3),
    }
    if vstream:
        info["video"] = {
            "codec": vstream.get("codec_name"),
            "width": vstream.get("width"),
            "height": vstream.get("height"),
            "fps": vstream.get("r_frame_rate"),
        }
        info["recommended_blend"] = recommend_blend(info["rel_path"])
        info["hyperframes_snippet"] = (
            f'<video src="assets/overlays/{p.name}" muted playsinline data-layout-ignore '
            f'data-start="0" data-duration="{min(9.8, round(info["duration_s"] - 0.1, 2))}" '
            f'data-track-index="8" style="position:absolute;inset:0;width:100%;height:100%;'
            f'object-fit:cover;pointer-events:none;mix-blend-mode:{info["recommended_blend"]["mix_blend_mode"]};"></video>'
        )
    if astream:
        info["audio"] = {
            "codec": astream.get("codec_name"),
            "sample_rate": astream.get("sample_rate"),
            "channels": astream.get("channels"),
        }
    return json.dumps(info, indent=2)


def tool_stage_asset(args: dict) -> str:
    root = get_root()
    src = resolve_asset_path(root, args["path"])
    dest_dir = Path(args["dest_dir"]).resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)
    out_name = (args.get("out_name") or src.name).strip()
    if Path(out_name).name != out_name:
        raise ValueError("out_name must be a plain filename without directory separators.")
    dst = dest_dir / out_name

    trim_start = args.get("trim_start")
    trim_duration = args.get("trim_duration")
    scale_1080p_24fps = bool(args.get("scale_1080p_24fps", False))
    is_video = src.suffix.lower() in OVERLAY_EXTS

    if (trim_start is not None) or (trim_duration is not None) or (scale_1080p_24fps and is_video):
        cmd = ["ffmpeg", "-y", "-v", "error"]
        if trim_start is not None:
            cmd += ["-ss", str(float(trim_start))]
        cmd += ["-i", str(src)]
        if trim_duration is not None:
            cmd += ["-t", str(float(trim_duration))]
        if is_video:
            cmd += ["-an"]
            if scale_1080p_24fps:
                cmd += [
                    "-vf", "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=24",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22", "-preset", "fast",
                ]
            else:
                cmd += ["-c:v", "copy"]
        else:
            cmd += ["-c:a", "pcm_s16le", "-ar", "48000"] if dst.suffix.lower() == ".wav" else ["-c:a", "copy"]
        cmd.append(str(dst))
        subprocess.run(cmd, check=True, timeout=180)
        method = "ffmpeg"
    else:
        shutil.copy2(src, dst)
        method = "copy"

    probe = ffprobe_info(dst)
    dur = round(float((probe.get("format") or {}).get("duration") or 0), 3)
    return json.dumps({
        "ok": True,
        "method": method,
        "src": str(src),
        "staged_path": str(dst),
        "size_mb": round(dst.stat().st_size / 1048576, 3),
        "duration_s": dur,
    }, indent=2)


TOOLS = [
    {
        "name": "vt_list_categories",
        "description": "List all clean overlay packs and SFX categories inside the local Video Tools library, plus recommended CSS mix-blend-mode and opacity defaults.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "vt_search_assets",
        "description": "Search the local Video Tools library of overlays (film grain, fog, light leaks, scratched film, lens flares, HUD targets, glitch, grunge type) and 2,100+ studio WAV SFX.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search keywords (e.g. 'fog', 'film grain', 'radio static', 'radar', 'thud')."},
                "kind": {"type": "string", "enum": ["overlay", "sfx", "all"], "description": "Asset type filter (default: all)."},
                "category": {"type": "string", "description": "Optional substring filter on pack/folder name."},
                "limit": {"type": "integer", "description": "Max results (1-50, default 20)."},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "vt_inspect_asset",
        "description": "Run ffprobe on a Video Tools overlay or SFX asset to inspect resolution, fps, codec, duration, audio channels, and get a ready-to-use HyperFrames snippet.",
        "inputSchema": {
            "type": "object",
            "required": ["path"],
            "properties": {
                "path": {"type": "string", "description": "Relative path from VIDEO_TOOLS_ROOT or absolute path inside it."},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "vt_stage_asset",
        "description": "Copy or FFmpeg-trim/normalize an overlay or SFX file from Video Tools into a project assets folder.",
        "inputSchema": {
            "type": "object",
            "required": ["path", "dest_dir"],
            "properties": {
                "path": {"type": "string", "description": "Relative path from VIDEO_TOOLS_ROOT or absolute path inside it."},
                "dest_dir": {"type": "string", "description": "Destination directory path (created if missing)."},
                "out_name": {"type": "string", "description": "Optional output filename."},
                "trim_start": {"type": "number", "description": "Optional trim start time in seconds."},
                "trim_duration": {"type": "number", "description": "Optional trim duration in seconds."},
                "scale_1080p_24fps": {"type": "boolean", "description": "When true on video overlays, re-encode muted 1920x1080 @ 24fps H.264 yuv420p (default: false)."},
            },
            "additionalProperties": False,
        },
    },
]


def call_tool(name: str, args: dict | None) -> tuple[bool, str]:
    a = args or {}
    if name == "vt_list_categories":
        return True, tool_list_categories()
    if name == "vt_search_assets":
        return True, tool_search_assets(a)
    if name == "vt_inspect_asset":
        return True, tool_inspect_asset(a)
    if name == "vt_stage_asset":
        return True, tool_stage_asset(a)
    return False, f"Unknown tool: {name}"


def send(msg: dict) -> None:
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
                ok, txt = call_tool(p.get("name"), p.get("arguments"))
                send({
                    "jsonrpc": "2.0",
                    "id": mid,
                    "result": {"content": [{"type": "text", "text": txt}], "isError": not ok},
                })
            except Exception as e:
                send({
                    "jsonrpc": "2.0",
                    "id": mid,
                    "result": {"content": [{"type": "text", "text": f"Error: {e}"}], "isError": True},
                })
        elif mid is not None:
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}})


if __name__ == "__main__":
    main()
