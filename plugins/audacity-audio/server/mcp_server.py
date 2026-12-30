#!/usr/bin/env python3
"""Stdio MCP server exposing Audacity 3.7.9 (mod-script-pipe), Audacity 4.0.2 GUI,
and installed VST3 FX plugins (via Spotify pedalboard) globally.

Tools:
  aa_status             Check Audacity 4, Audacity 3.7 pipe, Pedalboard & plugin counts
  aa_list_plugins       List installed VST3, Audacity built-in, and Nyquist plugins
  aa_inspect_vst3       Load a VST3 plugin and return exact parameter names/ranges/defaults
  aa_apply_vst3_chain   Process audio through an ordered chain of VST3 plugins via pedalboard
  aa_audacity_pipe      Send raw mod-script-pipe commands to Audacity 3.7.9
  aa_audacity_fx_chain  Import, run Audacity built-in/Nyquist FX commands, and export audio
  aa_analyze_audio      Measure peak dBFS, true peak dBTP, RMS, LUFS, LRA, duration, clipping
  aa_open_in_audacity   Open audio/project file(s) in Audacity 4.0.2 (or 3.7.9) GUI
"""
from __future__ import annotations

import ctypes
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any


def _preload_modern_vcruntime() -> None:
    """Preload bundled VC++ 14.44 DLLs so pedalboard/VST3s avoid outdated System32 msvcp140.dll."""
    if os.name != "nt":
        return
    vcdir = Path(sys.prefix) / "vcruntime"
    if not vcdir.is_dir():
        return
    try:
        os.add_dll_directory(str(vcdir))
    except Exception:
        pass
    os.environ["PATH"] = str(vcdir) + os.pathsep + os.environ.get("PATH", "")
    for name in (
        "vcruntime140.dll",
        "vcruntime140_1.dll",
        "msvcp140.dll",
        "msvcp140_1.dll",
        "msvcp140_2.dll",
        "msvcp140_atomic_wait.dll",
        "msvcp140_codecvt_ids.dll",
        "concrt140.dll",
    ):
        dll = vcdir / name
        if dll.is_file():
            try:
                ctypes.WinDLL(str(dll))
            except OSError:
                pass


_preload_modern_vcruntime()

SERVER_INFO = {"name": "audacity-audio", "version": "1.0.0"}

DEFAULT_AUDACITY4_EXE = r"C:\Program Files\Audacity 4\bin\Audacity4.exe"
DEFAULT_AUDACITY3_EXE = r"C:\Users\USER\AppData\Local\Programs\Audacity3\Audacity.exe"
DEFAULT_VST3_DIR = r"C:\Program Files\Common Files\VST3"
DEFAULT_KNOWN_PLUGINS = r"C:\Users\USER\AppData\Local\audacity\Audacity4\known_audio_plugins.json"

TO_PIPE = r"\\.\pipe\ToSrvPipe"
FROM_PIPE = r"\\.\pipe\FromSrvPipe"
PIPE_LOCK = threading.Lock()

SOUNDFILE_DIRECT_EXTS = {".wav", ".flac", ".ogg", ".aiff", ".aif", ".au", ".rf64", ".w64"}


def cfg_path(env_key: str, default: str) -> Path:
    return Path(os.environ.get(env_key, default).strip())


def find_ffmpeg() -> str:
    return shutil.which("ffmpeg") or "ffmpeg"


def find_ffprobe() -> str:
    return shutil.which("ffprobe") or "ffprobe"


def _norm_key(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.strip().lower()).strip("_")


def scan_vst3_files() -> list[dict[str, Any]]:
    vst_dir = cfg_path("VST3_DIR", DEFAULT_VST3_DIR)
    if not vst_dir.is_dir():
        return []
    known_map = _load_known_plugins_by_path()
    out: list[dict[str, Any]] = []
    for p in sorted(vst_dir.rglob("*.vst3")):
        if not p.exists():
            continue
        rel = p.relative_to(vst_dir)
        vendor = rel.parts[0] if len(rel.parts) > 1 else "Unknown"
        norm_p = str(p.resolve()).replace("/", "\\").lower()
        known = known_map.get(norm_p, {})
        attrs = (known.get("meta") or {}).get("attributes") or {}
        out.append({
            "source": "vst3",
            "name": attrs.get("title") or p.stem,
            "file_stem": p.stem,
            "vendor": (known.get("meta") or {}).get("vendor") or vendor,
            "category": attrs.get("description") or attrs.get("category") or "",
            "version": attrs.get("version") or "",
            "audacity4_state": known.get("state") or "NotScanned",
            "is_realtime_capable": attrs.get("isRealtimeCapable") == "true",
            "path": str(p),
        })
    return out


def _load_known_plugins_raw() -> list[dict[str, Any]]:
    kp = cfg_path("AUDACITY4_KNOWN_PLUGINS", DEFAULT_KNOWN_PLUGINS)
    if not kp.is_file():
        return []
    try:
        data = json.loads(kp.read_text(encoding="utf-8"))
        return data.get("plugins", []) if isinstance(data, dict) else []
    except Exception:
        return []


def _load_known_plugins_by_path() -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for entry in _load_known_plugins_raw():
        raw_p = str(entry.get("path", ""))
        if not raw_p:
            continue
        norm_p = raw_p.replace("/", "\\").lower()
        result[norm_p] = entry
    return result


def scan_audacity_plugins() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for entry in _load_known_plugins_raw():
        meta = entry.get("meta") or {}
        ptype = meta.get("type", "")
        if ptype == "BuiltIn":
            source = "audacity_builtin"
        elif ptype == "NyquistPlugin":
            source = "nyquist"
        else:
            continue
        attrs = meta.get("attributes") or {}
        name = attrs.get("title") or entry.get("path", "")
        key = (source, name.lower())
        if key in seen:
            continue
        seen.add(key)
        items.append({
            "source": source,
            "name": name,
            "vendor": meta.get("vendor") or "Audacity",
            "type": attrs.get("type") or "",
            "category": attrs.get("category") or "",
            "description": attrs.get("description") or "",
            "version": attrs.get("version") or "",
            "is_realtime_capable": attrs.get("isRealtimeCapable") == "true",
            "audacity4_state": entry.get("state") or "",
            "path": entry.get("path") or "",
        })

    # Also inspect Audacity 3 Plug-Ins folder for any extra .ny files not listed in Audacity 4
    a3_exe = cfg_path("AUDACITY3_EXE", DEFAULT_AUDACITY3_EXE)
    a3_ny_dir = a3_exe.parent / "Plug-Ins"
    if a3_ny_dir.is_dir():
        for ny in sorted(a3_ny_dir.glob("*.ny")):
            title = ny.stem
            try:
                head = ny.read_text(encoding="utf-8", errors="ignore")[:1000]
                m = re.search(r'^;name\s+"([^"]+)"', head, flags=re.MULTILINE | re.IGNORECASE)
                if m:
                    title = m.group(1)
            except Exception:
                pass
            key = ("nyquist", title.lower())
            if key not in seen:
                seen.add(key)
                items.append({
                    "source": "nyquist",
                    "name": title,
                    "vendor": "Audacity 3 Plug-Ins",
                    "type": "Nyquist",
                    "category": "",
                    "description": "",
                    "version": "",
                    "is_realtime_capable": False,
                    "audacity4_state": "Audacity3Only",
                    "path": str(ny),
                })
    return items


def resolve_vst3_path(plugin_ref: str) -> Path:
    cand = Path(plugin_ref)
    if cand.is_absolute() and cand.exists():
        return cand
    # Check relative to VST3_DIR
    vst_dir = cfg_path("VST3_DIR", DEFAULT_VST3_DIR)
    rel = vst_dir / plugin_ref
    if rel.exists():
        return rel

    q = plugin_ref.strip().lower()
    q_norm = _norm_key(plugin_ref)
    plugins = scan_vst3_files()
    # Exact matches first
    for p in plugins:
        if q in (p["name"].lower(), p["file_stem"].lower(), Path(p["path"]).name.lower()):
            return Path(p["path"])
    for p in plugins:
        if q_norm in (_norm_key(p["name"]), _norm_key(p["file_stem"])):
            return Path(p["path"])
    # Substring match
    matches = [p for p in plugins if q in p["name"].lower() or q in p["file_stem"].lower()]
    if len(matches) == 1:
        return Path(matches[0]["path"])
    if len(matches) > 1:
        names = ", ".join(m["file_stem"] for m in matches[:10])
        raise ValueError(f"Ambiguous VST3 plugin '{plugin_ref}'. Matches: {names}")
    raise FileNotFoundError(f"VST3 plugin not found: '{plugin_ref}'")


def _probe_pipe_exists(timeout_s: float = 0.25) -> bool:
    deadline = time.time() + timeout_s
    while True:
        try:
            pipes = os.listdir(r"\\.\pipe")
            if "ToSrvPipe" in pipes and "FromSrvPipe" in pipes:
                return True
        except OSError:
            pass
        if time.time() >= deadline:
            return False
        time.sleep(0.05)


def _launch_audacity3_minimized() -> None:
    a3_exe = cfg_path("AUDACITY3_EXE", DEFAULT_AUDACITY3_EXE)
    if not a3_exe.is_file():
        raise FileNotFoundError(f"Audacity 3 executable not found at {a3_exe}")
    # Clear stale crash-recovery files when launching a fresh automated instance
    # so the Automatic Crash Recovery modal cannot block mod-script-pipe.
    session_dir = a3_exe.parent / "Portable Settings" / "SessionData"
    if session_dir.is_dir():
        for stale in session_dir.glob("*.aup3unsaved*"):
            try:
                stale.unlink()
            except OSError:
                pass
    creationflags = 0
    startupinfo = None
    if os.name == "nt":
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startupinfo.wShowWindow = 6  # SW_MINIMIZE
        creationflags = getattr(subprocess, "DETACHED_PROCESS", 0)
    subprocess.Popen(
        [str(a3_exe)],
        cwd=str(a3_exe.parent),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        startupinfo=startupinfo,
        creationflags=creationflags,
    )


def _send_audacity_commands(
    commands: list[str],
    auto_launch: bool = True,
    launch_timeout_s: float = 20.0,
    command_timeout_s: float = 60.0,
) -> list[dict[str, str]]:
    if not commands:
        return []
    with PIPE_LOCK:
        if not _probe_pipe_exists(0.2):
            if not auto_launch:
                raise RuntimeError(
                    "Audacity 3.7.9 mod-script-pipe is not reachable. "
                    "Launch Audacity 3.7.9 or set auto_launch=true."
                )
            _launch_audacity3_minimized()
            if not _probe_pipe_exists(launch_timeout_s):
                raise RuntimeError(
                    f"Timed out waiting {launch_timeout_s}s for Audacity 3.7.9 pipe ({TO_PIPE})."
                )
            time.sleep(2.5)

        out_box: dict[str, Any] = {"last_cmd": None}

        def _worker() -> None:
            to_f = None
            from_f = None
            try:
                to_f = open(TO_PIPE, "w", encoding="utf-8")
                from_f = open(FROM_PIPE, "r", encoding="utf-8", errors="replace")
                results: list[dict[str, str]] = []
                for raw_cmd in commands:
                    cmd = raw_cmd.strip()
                    if not cmd:
                        continue
                    out_box["last_cmd"] = cmd
                    to_f.write(cmd + "\r\n\0")
                    to_f.flush()
                    lines: list[str] = []
                    saw_finished = False
                    while True:
                        line = from_f.readline()
                        if not line:
                            break
                        s = line.rstrip("\r\n")
                        if "BatchCommand finished:" in s:
                            saw_finished = True
                        if s == "" and saw_finished:
                            break
                        if s != "":
                            lines.append(s)
                    resp = "\n".join(lines)
                    status = "OK" if "BatchCommand finished: OK" in resp else (
                        "FAILED" if "BatchCommand finished: Failed" in resp else "UNKNOWN"
                    )
                    results.append({"command": cmd, "status": status, "response": resp})
                out_box["results"] = results
            except Exception as e:
                out_box["error"] = e
            finally:
                if to_f:
                    try:
                        to_f.close()
                    except Exception:
                        pass
                if from_f:
                    try:
                        from_f.close()
                    except Exception:
                        pass

        t = threading.Thread(target=_worker, daemon=True)
        t.start()
        t.join(timeout=command_timeout_s)
        if t.is_alive():
            raise TimeoutError(
                f"Audacity 3.7.9 pipe command timed out after {command_timeout_s}s "
                f"(last_cmd={out_box.get('last_cmd')!r})."
            )
        if "error" in out_box:
            raise out_box["error"]
        return out_box.get("results", [])


def _decode_to_temp_wav(input_path: Path) -> Path:
    """Strictly raw PCM decoding via FFmpeg (NO -af filters)."""
    fd, tmp_name = tempfile.mkstemp(prefix="aa_dec_", suffix=".wav")
    os.close(fd)
    tmp_path = Path(tmp_name)
    cmd = [
        find_ffmpeg(),
        "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(input_path),
        "-vn", "-c:a", "pcm_f32le",
        str(tmp_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    return tmp_path


def _measure_audio(path: Path) -> dict[str, Any]:
    import numpy as np
    import soundfile as sf

    if not path.is_file():
        raise FileNotFoundError(f"Audio file not found: {path}")

    info: dict[str, Any] = {"path": str(path), "size_bytes": path.stat().st_size}

    # ffprobe container metadata (read-only)
    try:
        pr = subprocess.check_output(
            [
                find_ffprobe(), "-v", "error",
                "-select_streams", "a:0",
                "-show_entries", "stream=codec_name,sample_rate,channels,bit_rate,bits_per_raw_sample:format=duration",
                "-of", "json",
                str(path),
            ],
            text=True,
        )
        pj = json.loads(pr)
        st = (pj.get("streams") or [{}])[0]
        fmt = pj.get("format") or {}
        info["codec"] = st.get("codec_name")
        info["sample_rate"] = int(st["sample_rate"]) if st.get("sample_rate") else None
        info["channels"] = int(st["channels"]) if st.get("channels") else None
        info["bit_rate"] = int(st["bit_rate"]) if st.get("bit_rate") else None
        info["duration_s"] = round(float(fmt["duration"]), 4) if fmt.get("duration") else None
    except Exception as e:
        info["ffprobe_warning"] = str(e)

    # Sample-level peak, RMS, clipping via soundfile + numpy
    tmp_wav: Path | None = None
    try:
        read_path = path
        if path.suffix.lower() not in SOUNDFILE_DIRECT_EXTS:
            tmp_wav = _decode_to_temp_wav(path)
            read_path = tmp_wav
        data, sr = sf.read(str(read_path), dtype="float32", always_2d=True)
        info["sample_rate"] = int(sr)
        info["channels"] = int(data.shape[1])
        info["frames"] = int(data.shape[0])
        info["duration_s"] = round(float(data.shape[0]) / float(sr), 4) if sr > 0 else 0.0
        if data.size > 0:
            abs_data = np.abs(data)
            peak = float(np.max(abs_data))
            rms = float(np.sqrt(np.mean(np.square(data, dtype=np.float64))))
            clipped = int(np.sum(abs_data >= 0.9999))
            info["peak_linear"] = round(peak, 6)
            info["peak_dbfs"] = round(20.0 * math.log10(peak), 2) if peak > 1e-12 else -120.0
            info["rms_dbfs"] = round(20.0 * math.log10(rms), 2) if rms > 1e-12 else -120.0
            info["crest_factor_db"] = round(info["peak_dbfs"] - info["rms_dbfs"], 2) if peak > 1e-12 and rms > 1e-12 else 0.0
            info["clipped_samples"] = clipped
            info["is_clipping"] = clipped > 0
            info["is_silent"] = peak < 1e-6
    except Exception as e:
        info["sample_analysis_error"] = str(e)
    finally:
        if tmp_wav and tmp_wav.exists():
            tmp_wav.unlink(missing_ok=True)

    # Read-only EBU R128 loudness measurement via FFmpeg (no audio output written)
    try:
        r = subprocess.run(
            [
                find_ffmpeg(), "-hide_banner", "-nostats",
                "-i", str(path),
                "-vn",
                "-af", "ebur128=peak=true",
                "-f", "null", "-",
            ],
            capture_output=True,
            text=True,
        )
        txt = r.stderr or ""
        summary = txt.split("Summary:")[-1] if "Summary:" in txt else txt
        m_i = re.findall(r"\bI:\s*(-?[\d.]+)\s*LUFS", summary)
        m_lra = re.findall(r"\bLRA:\s*(-?[\d.]+)\s*LU", summary)
        m_tp = re.findall(r"\bPeak:\s*(-?[\d.]+)\s*dBFS", summary)
        if m_i:
            info["integrated_lufs"] = float(m_i[-1])
        if m_lra:
            info["lra_lu"] = float(m_lra[-1])
        if m_tp:
            info["true_peak_dbtp"] = float(m_tp[-1])
    except Exception as e:
        info["ebur128_warning"] = str(e)

    return info


def _coerce_param_value(param: Any, raw_val: Any) -> Any:
    if raw_val is None:
        return None
    ptype = getattr(param, "type", None)
    valid_vals = getattr(param, "valid_values", None)
    if ptype is bool:
        if isinstance(raw_val, bool):
            return raw_val
        s = str(raw_val).strip().lower()
        if s in ("true", "1", "yes", "on"):
            return True
        if s in ("false", "0", "no", "off"):
            return False
    if valid_vals:
        # Handle enum/choice parameters
        if raw_val in valid_vals:
            return raw_val
        s = str(raw_val).strip().lower()
        for v in valid_vals:
            if str(v).strip().lower() == s:
                return v
    if ptype is float or isinstance(getattr(param, "raw_value", None), float):
        try:
            return float(raw_val)
        except Exception:
            pass
    return raw_val


def _find_param_key(plugin: Any, key: str) -> str:
    params = plugin.parameters
    if key in params:
        return key
    kn = _norm_key(key)
    for k, p in params.items():
        if _norm_key(k) == kn:
            return k
        name = getattr(p, "name", "")
        if name and _norm_key(name) == kn:
            return k
    available = ", ".join(list(params.keys())[:25])
    raise KeyError(f"Unknown parameter '{key}'. Sample keys: {available}")


def _format_audacity_params(params: dict[str, Any] | None) -> str:
    if not params:
        return ""
    parts: list[str] = []
    for k, v in params.items():
        if isinstance(v, bool):
            parts.append(f'{k}="{"1" if v else "0"}"')
        elif isinstance(v, (int, float)):
            parts.append(f"{k}={v}")
        else:
            s = str(v).replace('"', '\\"')
            parts.append(f'{k}="{s}"')
    return " ".join(parts)


# ---------------------------------------------------------------------------
# Tool handlers
# ---------------------------------------------------------------------------

def tool_status() -> str:
    a4_exe = cfg_path("AUDACITY4_EXE", DEFAULT_AUDACITY4_EXE)
    a3_exe = cfg_path("AUDACITY3_EXE", DEFAULT_AUDACITY3_EXE)
    vst_dir = cfg_path("VST3_DIR", DEFAULT_VST3_DIR)

    vst_plugins = scan_vst3_files()
    aud_plugins = scan_audacity_plugins()
    state_counts: dict[str, int] = {}
    vendor_counts: dict[str, int] = {}
    for p in vst_plugins:
        st = p["audacity4_state"]
        state_counts[st] = state_counts.get(st, 0) + 1
        vnd = p["vendor"]
        vendor_counts[vnd] = vendor_counts.get(vnd, 0) + 1

    pb_ver = None
    sf_ver = None
    try:
        import pedalboard
        pb_ver = pedalboard.__version__
    except Exception:
        pass
    try:
        import soundfile
        sf_ver = soundfile.__version__
    except Exception:
        pass

    result = {
        "audacity4": {
            "exe": str(a4_exe),
            "installed": a4_exe.is_file(),
            "known_plugins_path": str(cfg_path("AUDACITY4_KNOWN_PLUGINS", DEFAULT_KNOWN_PLUGINS)),
            "vst3_states": state_counts,
        },
        "audacity3": {
            "exe": str(a3_exe),
            "installed": a3_exe.is_file(),
            "mod_script_pipe_dll": (a3_exe.parent / "modules" / "mod-script-pipe.dll").is_file(),
            "portable_settings": (a3_exe.parent / "Portable Settings" / "audacity.cfg").is_file(),
            "pipe_reachable_now": _probe_pipe_exists(0.15),
        },
        "python_audio_engine": {
            "python": sys.executable,
            "pedalboard_version": pb_ver,
            "soundfile_version": sf_ver,
        },
        "vst3_library": {
            "dir": str(vst_dir),
            "total_vst3_files": len(vst_plugins),
            "by_vendor": vendor_counts,
        },
        "audacity_native_fx": {
            "builtin_count": sum(1 for p in aud_plugins if p["source"] == "audacity_builtin"),
            "nyquist_count": sum(1 for p in aud_plugins if p["source"] == "nyquist"),
        },
    }
    return json.dumps(result, indent=2)


def tool_list_plugins(args: dict[str, Any]) -> str:
    source = (args.get("source") or "all").strip().lower()
    vendor_q = (args.get("vendor") or "").strip().lower()
    query = (args.get("query") or "").strip().lower()

    items: list[dict[str, Any]] = []
    if source in ("all", "vst3"):
        items.extend(scan_vst3_files())
    if source in ("all", "audacity_builtin", "nyquist"):
        for p in scan_audacity_plugins():
            if source == "all" or p["source"] == source:
                items.append(p)

    if vendor_q:
        items = [p for p in items if vendor_q in str(p.get("vendor", "")).lower()]
    if query:
        items = [
            p for p in items
            if query in str(p.get("name", "")).lower()
            or query in str(p.get("category", "")).lower()
            or query in str(p.get("description", "")).lower()
            or query in str(p.get("path", "")).lower()
        ]

    return json.dumps({"count": len(items), "plugins": items}, indent=2)


def tool_inspect_vst3(args: dict[str, Any]) -> str:
    from pedalboard import load_plugin

    plugin_ref = str(args["plugin"])
    plugin_name = args.get("plugin_name")
    vst_path = resolve_vst3_path(plugin_ref)
    plug = load_plugin(str(vst_path), plugin_name=plugin_name) if plugin_name else load_plugin(str(vst_path))

    params_out: dict[str, Any] = {}
    for k, param in plug.parameters.items():
        entry: dict[str, Any] = {
            "name": getattr(param, "name", k),
            "label": getattr(param, "label", ""),
            "type": getattr(param, "type", None).__name__ if getattr(param, "type", None) else str(type(getattr(param, "raw_value", None)).__name__),
            "value": getattr(param, "raw_value", None),
        }
        try:
            disp = str(getattr(plug, k))
            entry["display_value"] = disp
        except Exception:
            pass
        rng = getattr(param, "range", None)
        if rng is not None:
            entry["range"] = [rng[0], rng[1], rng[2] if len(rng) > 2 else None]
        valid = getattr(param, "valid_values", None)
        if valid:
            entry["valid_values"] = [str(v) for v in list(valid)[:40]]
        params_out[k] = entry

    return json.dumps(
        {
            "plugin": getattr(plug, "name", vst_path.stem),
            "path": str(vst_path),
            "is_effect": getattr(plug, "is_effect", None),
            "is_instrument": getattr(plug, "is_instrument", None),
            "reported_latency_samples": getattr(plug, "reported_latency_samples", 0),
            "parameter_count": len(params_out),
            "parameters": params_out,
        },
        indent=2,
        default=str,
    )


def tool_apply_vst3_chain(args: dict[str, Any]) -> str:
    import numpy as np
    import soundfile as sf
    from pedalboard import Pedalboard, load_plugin

    input_path = Path(str(args["input_path"])).resolve()
    output_path = Path(str(args["output_path"])).resolve()
    chain_cfg = args.get("chain") or []
    if not input_path.is_file():
        raise FileNotFoundError(f"Input file not found: {input_path}")
    if not isinstance(chain_cfg, list) or not chain_cfg:
        raise ValueError("chain must be a non-empty list of VST3 plugin steps.")

    before = _measure_audio(input_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    tmp_in: Path | None = None
    try:
        read_path = input_path
        if input_path.suffix.lower() not in SOUNDFILE_DIRECT_EXTS:
            tmp_in = _decode_to_temp_wav(input_path)
            read_path = tmp_in

        audio, sr = sf.read(str(read_path), dtype="float32", always_2d=True)
        # pedalboard expects (channels, samples)
        buf = np.ascontiguousarray(audio.T, dtype=np.float32)

        applied_steps: list[dict[str, Any]] = []
        board = Pedalboard([])
        for step in chain_cfg:
            if not isinstance(step, dict) or not step.get("plugin"):
                raise ValueError(f"Invalid chain step: {step}")
            vst_path = resolve_vst3_path(str(step["plugin"]))
            pname = step.get("plugin_name")
            plug = load_plugin(str(vst_path), plugin_name=pname) if pname else load_plugin(str(vst_path))

            preset_path = step.get("preset_path")
            if preset_path:
                pp = Path(str(preset_path))
                if not pp.is_file():
                    raise FileNotFoundError(f"Preset not found: {pp}")
                plug.load_preset(str(pp))

            set_params: dict[str, Any] = {}
            for k, raw_val in (step.get("params") or {}).items():
                real_k = _find_param_key(plug, str(k))
                coerced = _coerce_param_value(plug.parameters[real_k], raw_val)
                setattr(plug, real_k, coerced)
                set_params[real_k] = str(getattr(plug, real_k))

            board.append(plug)
            applied_steps.append({
                "plugin": getattr(plug, "name", vst_path.stem),
                "path": str(vst_path),
                "params_applied": set_params,
            })

        processed = board(buf, int(sr), reset=True)

        # Optional linear gain / safety peak normalization only if explicitly requested
        gain_db = args.get("gain_db")
        if gain_db is not None:
            processed = processed * float(10.0 ** (float(gain_db) / 20.0))
        norm_peak_db = args.get("normalize_peak_db")
        if norm_peak_db is not None:
            cur_peak = float(np.max(np.abs(processed))) if processed.size else 0.0
            if cur_peak > 1e-12:
                target_lin = float(10.0 ** (float(norm_peak_db) / 20.0))
                processed = processed * (target_lin / cur_peak)

        subtype = str(args.get("bit_depth") or "PCM_24").upper()
        if subtype not in ("PCM_16", "PCM_24", "PCM_32", "FLOAT", "DOUBLE"):
            subtype = "PCM_24"
        out_data = np.ascontiguousarray(processed.T, dtype=np.float32)
        sf.write(str(output_path), out_data, int(sr), subtype=subtype)
    finally:
        if tmp_in and tmp_in.exists():
            tmp_in.unlink(missing_ok=True)

    after = _measure_audio(output_path)
    return json.dumps(
        {
            "input_path": str(input_path),
            "output_path": str(output_path),
            "subtype": subtype,
            "chain_applied": applied_steps,
            "before": before,
            "after": after,
        },
        indent=2,
    )


def tool_audacity_pipe(args: dict[str, Any]) -> str:
    commands = args.get("commands") or []
    if isinstance(commands, str):
        commands = [commands]
    if not isinstance(commands, list) or not commands:
        raise ValueError("commands must be a non-empty list of Audacity mod-script-pipe command strings.")
    auto_launch = bool(args.get("auto_launch", True))
    results = _send_audacity_commands([str(c) for c in commands], auto_launch=auto_launch)
    return json.dumps({"results": results}, indent=2)


def tool_audacity_fx_chain(args: dict[str, Any]) -> str:
    input_path = Path(str(args["input_path"])).resolve()
    output_path = Path(str(args["output_path"])).resolve()
    effects = args.get("effects") or []
    auto_launch = bool(args.get("auto_launch", True))
    if not input_path.is_file():
        raise FileNotFoundError(f"Input file not found: {input_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    before = _measure_audio(input_path)
    channels = int(args.get("num_channels") or before.get("channels") or 2)

    tmp_in: Path | None = None
    try:
        import_path = input_path
        if input_path.suffix.lower() not in (".wav", ".flac", ".ogg", ".mp3", ".aiff", ".aif"):
            tmp_in = _decode_to_temp_wav(input_path)
            import_path = tmp_in

        in_str = str(import_path).replace("\\", "/")
        out_str = str(output_path).replace("\\", "/")

        cmds: list[str] = [
            "SelectAll:",
            "RemoveTracks:",
            f'Import2: Filename="{in_str}"',
            "SelectAll:",
        ]
        for step in effects:
            if isinstance(step, str):
                cmds.append(step if ":" in step else f"{step}:")
            elif isinstance(step, dict) and step.get("command"):
                cname = str(step["command"]).strip().rstrip(":")
                pstr = _format_audacity_params(step.get("params"))
                cmds.append(f"{cname}: {pstr}".strip() if pstr else f"{cname}:")
            else:
                raise ValueError(f"Invalid effect step: {step}")

        cmds.append(f'Export2: Filename="{out_str}" NumChannels={channels}')
        cmds.extend(["SelectAll:", "RemoveTracks:"])

        responses = _send_audacity_commands(cmds, auto_launch=auto_launch)
    finally:
        if tmp_in and tmp_in.exists():
            tmp_in.unlink(missing_ok=True)

    after = _measure_audio(output_path) if output_path.is_file() else {"error": "Export file was not created."}
    return json.dumps(
        {
            "input_path": str(input_path),
            "output_path": str(output_path),
            "commands_executed": responses,
            "before": before,
            "after": after,
        },
        indent=2,
    )


def tool_analyze_audio(args: dict[str, Any]) -> str:
    return json.dumps(_measure_audio(Path(str(args["path"])).resolve()), indent=2)


def tool_open_in_audacity(args: dict[str, Any]) -> str:
    raw_paths = args.get("paths") or args.get("path")
    if isinstance(raw_paths, str):
        paths = [raw_paths]
    elif isinstance(raw_paths, list):
        paths = [str(p) for p in raw_paths]
    else:
        paths = []
    version = str(args.get("version") or "4").strip()
    exe = cfg_path("AUDACITY3_EXE", DEFAULT_AUDACITY3_EXE) if version == "3" else cfg_path("AUDACITY4_EXE", DEFAULT_AUDACITY4_EXE)
    if not exe.is_file():
        raise FileNotFoundError(f"Audacity executable not found: {exe}")

    resolved = [str(Path(p).resolve()) for p in paths if Path(p).exists()]
    creationflags = getattr(subprocess, "DETACHED_PROCESS", 0) if os.name == "nt" else 0
    proc = subprocess.Popen(
        [str(exe), *resolved],
        cwd=str(exe.parent),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creationflags,
    )
    return json.dumps(
        {
            "launched": str(exe),
            "version": version,
            "pid": proc.pid,
            "files_opened": resolved,
        },
        indent=2,
    )


# ---------------------------------------------------------------------------
# MCP Tool Schemas
# ---------------------------------------------------------------------------

TOOLS = [
    {
        "name": "aa_status",
        "description": "Check Audacity 4.0.2, portable Audacity 3.7.9 (mod-script-pipe), Pedalboard VST3 engine, and counts of installed VST3, Built-in, and Nyquist plugins.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "aa_list_plugins",
        "description": "List installed FX plugins across VST3 (FabFilter, iZotope Neutron 5, Ozone 12, Slate Digital Fresh Air), Audacity Built-in effects, and Nyquist plugins.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "enum": ["all", "vst3", "audacity_builtin", "nyquist"]},
                "vendor": {"type": "string", "description": "Filter by vendor substring (e.g. 'FabFilter', 'iZotope', 'Slate')."},
                "query": {"type": "string", "description": "Case-insensitive search query on plugin name/category/description."},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "aa_inspect_vst3",
        "description": "Load a VST3 plugin via Pedalboard and inspect its exact parameter names, current values, types, ranges, and valid options.",
        "inputSchema": {
            "type": "object",
            "required": ["plugin"],
            "properties": {
                "plugin": {"type": "string", "description": "Friendly name (e.g. 'FabFilter Pro-Q 3', 'Fresh Air') or full .vst3 path."},
                "plugin_name": {"type": "string", "description": "Optional sub-plugin name inside a multi-plugin VST3 bundle."},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "aa_apply_vst3_chain",
        "description": "Process an audio file through an ordered chain of installed VST3 plugins (FabFilter, Neutron 5, Ozone 12, Fresh Air) using Pedalboard, returning before/after loudness and peak metrics.",
        "inputSchema": {
            "type": "object",
            "required": ["input_path", "output_path", "chain"],
            "properties": {
                "input_path": {"type": "string", "description": "Source audio or video file path."},
                "output_path": {"type": "string", "description": "Destination audio file path (.wav, .flac, .ogg, .aiff)."},
                "chain": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["plugin"],
                        "properties": {
                            "plugin": {"type": "string"},
                            "plugin_name": {"type": "string"},
                            "preset_path": {"type": "string"},
                            "params": {"type": "object"},
                        },
                    },
                },
                "bit_depth": {"type": "string", "enum": ["PCM_16", "PCM_24", "PCM_32", "FLOAT", "DOUBLE"]},
                "gain_db": {"type": "number", "description": "Optional linear trim in dB after processing."},
                "normalize_peak_db": {"type": "number", "description": "Optional peak ceiling normalization in dBFS after processing."},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "aa_audacity_pipe",
        "description": "Send raw mod-script-pipe commands to portable Audacity 3.7.9 (auto-launching minimized if needed).",
        "inputSchema": {
            "type": "object",
            "required": ["commands"],
            "properties": {
                "commands": {"type": "array", "items": {"type": "string"}},
                "auto_launch": {"type": "boolean", "default": True},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "aa_audacity_fx_chain",
        "description": "Import an audio file into Audacity 3.7.9, apply Audacity built-in or Nyquist FX commands, export the result, clear temporary tracks, and return before/after metrics.",
        "inputSchema": {
            "type": "object",
            "required": ["input_path", "output_path", "effects"],
            "properties": {
                "input_path": {"type": "string"},
                "output_path": {"type": "string"},
                "effects": {
                    "type": "array",
                    "items": {
                        "oneOf": [
                            {"type": "string"},
                            {
                                "type": "object",
                                "required": ["command"],
                                "properties": {
                                    "command": {"type": "string"},
                                    "params": {"type": "object"},
                                },
                            },
                        ]
                    },
                },
                "num_channels": {"type": "integer"},
                "auto_launch": {"type": "boolean", "default": True},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "aa_analyze_audio",
        "description": "Read-only audio measurement returning duration, sample rate, channels, codec, peak dBFS, true peak dBTP, RMS dBFS, crest factor, integrated LUFS, LRA, and clipping count.",
        "inputSchema": {
            "type": "object",
            "required": ["path"],
            "properties": {"path": {"type": "string"}},
            "additionalProperties": False,
        },
    },
    {
        "name": "aa_open_in_audacity",
        "description": "Open one or more audio/project files in the Audacity 4.0.2 GUI (default) or Audacity 3.7.9 (version='3') for timeline editing and real-time FX tweaking.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "paths": {"type": "array", "items": {"type": "string"}},
                "version": {"type": "string", "enum": ["4", "3"]},
            },
            "additionalProperties": False,
        },
    },
]


def call_tool(name: str | None, args: dict[str, Any] | None) -> tuple[bool, str]:
    a = args or {}
    if name == "aa_status":
        return True, tool_status()
    if name == "aa_list_plugins":
        return True, tool_list_plugins(a)
    if name == "aa_inspect_vst3":
        return True, tool_inspect_vst3(a)
    if name == "aa_apply_vst3_chain":
        return True, tool_apply_vst3_chain(a)
    if name == "aa_audacity_pipe":
        return True, tool_audacity_pipe(a)
    if name == "aa_audacity_fx_chain":
        return True, tool_audacity_fx_chain(a)
    if name == "aa_analyze_audio":
        return True, tool_analyze_audio(a)
    if name == "aa_open_in_audacity":
        return True, tool_open_in_audacity(a)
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
