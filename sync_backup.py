#!/usr/bin/env python3
"""Sync Antigravity skills, plugins, and MCP configs into this backup repo.

Copies from live local directories into this repository ONLY. Never modifies
source files, never copies virtual environments or node_modules, and redacts
known secrets in the copied backup files.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
GEMINI_CONFIG = Path(r"C:\Users\USER\.gemini\config")
SRC_SKILLS = GEMINI_CONFIG / "skills"
SRC_PLUGINS = GEMINI_CONFIG / "plugins"
SRC_MCP_CONFIG = GEMINI_CONFIG / "mcp_config.json"
SRC_CONFIG = GEMINI_CONFIG / "config.json"
SRC_WIKIMEDIA_DIR = Path(r"C:\Users\USER\AppData\Local\Programs\wikimedia-mcp")
SRC_WIKIMEDIA_SERVER = SRC_WIKIMEDIA_DIR / "server.py"

AUDACITY_VENV_PY = SRC_PLUGINS / "audacity-audio" / ".venv" / "Scripts" / "python.exe"
WIKIMEDIA_VENV_PY = SRC_WIKIMEDIA_DIR / ".venv" / "Scripts" / "python.exe"

SKIP_DIR_NAMES = {".venv", "venv", "node_modules", "__pycache__", ".git"}
GOCSPX_RE = re.compile(r"GOCSPX-[A-Za-z0-9_\-]+")


def _win_long(path: Path) -> str:
    s = str(path.resolve())
    if os.name == "nt" and not s.startswith("\\\\?\\"):
        return "\\\\?\\" + s
    return s


def _handle_remove_readonly(func, path, exc_info):
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except Exception:
        raise


def clean_dir(path: Path) -> None:
    if path.exists():
        shutil.rmtree(_win_long(path), onerror=_handle_remove_readonly)
    path.mkdir(parents=True, exist_ok=True)


def copy_tree_filtered(src: Path, dst: Path, skip_rel_paths: set[str] | None = None) -> int:
    skip_rel_paths = {p.replace("\\", "/").strip("/") for p in (skip_rel_paths or set())}
    copied = 0
    src_resolved = src.resolve()

    for dirpath, dirnames, filenames in os.walk(_win_long(src_resolved)):
        dp = Path(dirpath.removeprefix("\\\\?\\")) if dirpath.startswith("\\\\?\\") else Path(dirpath)
        rel_dir = dp.relative_to(src_resolved)
        rel_dir_posix = "" if str(rel_dir) == "." else rel_dir.as_posix()

        # Filter subdirectories in place
        kept_dirs = []
        for d in sorted(dirnames):
            if d in SKIP_DIR_NAMES:
                continue
            cand_rel = f"{rel_dir_posix}/{d}" if rel_dir_posix else d
            if cand_rel in skip_rel_paths:
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs

        target_dir = dst / rel_dir if rel_dir_posix else dst
        os.makedirs(_win_long(target_dir), exist_ok=True)

        for fn in sorted(filenames):
            src_file = dp / fn
            dst_file = target_dir / fn
            shutil.copy2(_win_long(src_file), _win_long(dst_file))
            copied += 1

    return copied


def write_pip_freeze(python_exe: Path, out_file: Path) -> None:
    if not python_exe.exists():
        print(f"WARNING: Python venv not found for pip freeze: {python_exe}", file=sys.stderr)
        return
    proc = subprocess.run(
        [str(python_exe), "-m", "pip", "freeze"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode != 0:
        uv_exe = shutil.which("uv")
        if not uv_exe:
            raise RuntimeError(
                f"pip freeze failed for {python_exe} and 'uv' was not found:\n{proc.stderr}"
            )
        proc = subprocess.run(
            [uv_exe, "pip", "freeze", "--python", str(python_exe)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(proc.stdout.replace("\r\n", "\n"), encoding="utf-8", newline="\n")
    print(f"Wrote {out_file.relative_to(REPO_ROOT)} ({len(proc.stdout.splitlines())} packages)")


def redact_secrets() -> None:
    # 1. Fish Audio MCP API key
    fish_cfg = REPO_ROOT / "plugins" / "fish-audio" / "mcp_config.json"
    if fish_cfg.exists():
        data = json.loads(fish_cfg.read_text(encoding="utf-8"))
        env = data.get("mcpServers", {}).get("fish-audio", {}).get("env", {})
        if "FISH_API_KEY" in env:
            env["FISH_API_KEY"] = "<YOUR_FISH_API_KEY>"
            fish_cfg.write_text(
                json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
                newline="\n",
            )
            print("Redacted FISH_API_KEY in plugins/fish-audio/mcp_config.json")

    # 2. Google OAuth clientSecret in marketplace plugins
    for plugin_name in ("gcalendar", "gdrive", "gslides"):
        auth_file = REPO_ROOT / "plugins" / plugin_name / "auth.json"
        if auth_file.exists():
            raw = auth_file.read_text(encoding="utf-8")
            updated = GOCSPX_RE.sub("<REDACTED_REINSTALL_FROM_MARKETPLACE>", raw)
            if updated != raw:
                auth_file.write_text(updated, encoding="utf-8", newline="\n")
                print(f"Redacted clientSecret in plugins/{plugin_name}/auth.json")

    # 3. Safety sweep across all copied *.json files
    issues: list[str] = []
    for json_path in REPO_ROOT.rglob("*.json"):
        if ".git" in json_path.parts:
            continue
        try:
            text = json_path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if GOCSPX_RE.search(text):
            issues.append(f"Unredacted GOCSPX secret in {json_path.relative_to(REPO_ROOT)}")
        if '"FISH_API_KEY"' in text:
            m = re.search(r'"FISH_API_KEY"\s*:\s*"([^"]*)"', text)
            if m and m.group(1) not in ("", "<YOUR_FISH_API_KEY>"):
                issues.append(f"Unredacted FISH_API_KEY in {json_path.relative_to(REPO_ROOT)}")

    if issues:
        raise RuntimeError("Secret safety sweep failed:\n" + "\n".join(issues))
    print("JSON secret safety sweep passed (0 issues).")


def main() -> None:
    print(f"Syncing backup into: {REPO_ROOT}")

    # 1. Standalone skills
    dst_skills = REPO_ROOT / "skills"
    clean_dir(dst_skills)
    n_skills = copy_tree_filtered(SRC_SKILLS, dst_skills)
    print(f"Copied skills/: {n_skills} files")

    # 2. Plugins (skip runtime batches in google-flow-kit)
    dst_plugins = REPO_ROOT / "plugins"
    clean_dir(dst_plugins)
    n_plugins = copy_tree_filtered(
        SRC_PLUGINS,
        dst_plugins,
        skip_rel_paths={"google-flow-kit/batches"},
    )
    print(f"Copied plugins/: {n_plugins} files")

    # 3. MCP configs & custom local wikimedia-mcp server
    dst_mcp = REPO_ROOT / "mcp"
    clean_dir(dst_mcp)
    shutil.copy2(_win_long(SRC_MCP_CONFIG), _win_long(dst_mcp / "mcp_config.json"))
    shutil.copy2(_win_long(SRC_CONFIG), _win_long(dst_mcp / "config.json"))
    wm_dst = dst_mcp / "wikimedia-mcp"
    wm_dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(_win_long(SRC_WIKIMEDIA_SERVER), _win_long(wm_dst / "server.py"))
    print("Copied mcp/: mcp_config.json, config.json, wikimedia-mcp/server.py")

    # 4. Reproducible requirements.txt files from excluded venvs
    write_pip_freeze(AUDACITY_VENV_PY, dst_plugins / "audacity-audio" / "requirements.txt")
    write_pip_freeze(WIKIMEDIA_VENV_PY, wm_dst / "requirements.txt")

    # 5. Redact secrets in copied files ONLY
    redact_secrets()
    print("Sync complete.")


if __name__ == "__main__":
    main()
