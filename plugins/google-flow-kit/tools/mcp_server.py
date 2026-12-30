#!/usr/bin/env python3
"""Zero-dependency stdio MCP server exposing Google Flow Kit to Claude Code and T3 Code.

Tools:
  flow_check_session        check browser, sign-in status, and anti-flag guard
  flow_credits              read Google Flow plan credits + backup AI credits
  flow_guard_status         show hourly/daily rolling counts, pauses, and recent log
  flow_generate_image       generate a $0 Nano Banana 3 still (1K or 2K)
  flow_generate_images_batch  generate up to 4 stills in parallel in one hidden tab
  flow_generate_video       generate an Omni Flash video clip (Frames or Ingredients mode, 1080p download, --recover supported)
"""
import json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
try:
    import nowindow  # noqa: F401
except Exception:
    pass
FLOW_CLI = os.path.join(HERE, "flow.py")
SERVER_INFO = {"name": "google-flow-kit", "version": "1.0.0"}

TOOLS = [
    {
        "name": "flow_check_session",
        "description": "Check whether browser-harness, the isolated Flow browser, Google Flow sign-in, and the anti-flag guard are ready.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "flow_credits",
        "description": "Read the signed-in Google Flow plan credit balance (plus reset date) and backup AI credit balance.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "flow_guard_status",
        "description": "Show current rolling hourly/daily submission counts, active cooldown pauses, and recent Flow events.",
        "inputSchema": {
            "type": "object",
            "properties": {"log_lines": {"type": "integer", "description": "Recent log entries to include (default 5)"}},
            "additionalProperties": False,
        },
    },
    {
        "name": "flow_generate_image",
        "description": "Generate a $0 Nano Banana 3 still on Google Flow using the hidden headless browser with human-like input. Saves PNG/JPG to out_path.",
        "inputSchema": {
            "type": "object",
            "required": ["prompt", "out_path"],
            "properties": {
                "prompt": {"type": "string", "description": "Full image prompt"},
                "out_path": {"type": "string", "description": "Output image path (e.g. out/still_01.png)"},
                "model": {"type": "string", "description": "Flow image model label (default: Nano Banana 3)"},
                "aspect": {"type": "string", "enum": ["9:16", "16:9", "1:1", "4:3", "3:4"], "description": "Aspect ratio (default: 9:16)"},
                "resolution": {"type": "string", "enum": ["1K", "2K"], "description": "Download resolution (default: 1K; 2K uses Flow upscale)"},
                "images": {"type": "array", "items": {"type": "string"}, "description": "Optional reference image file paths"},
                "workdir": {"type": "string", "description": "Project folder where jobs/flow_project.json is stored (defaults to cwd)"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "flow_generate_images_batch",
        "description": "Generate up to 4 stills side by side in one hidden Flow tab using deterministic grid-order tile matching.",
        "inputSchema": {
            "type": "object",
            "required": ["jobs"],
            "properties": {
                "parallel": {"type": "integer", "description": "Concurrent stills generating at once (1-4, default 4)"},
                "workdir": {"type": "string", "description": "Project folder where jobs/flow_project.json is stored (defaults to cwd)"},
                "jobs": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["out", "prompt"],
                        "properties": {
                            "out": {"type": "string"},
                            "prompt": {"type": "string"},
                            "images": {"type": "array", "items": {"type": "string"}},
                            "aspect": {"type": "string"},
                            "resolution": {"type": "string"},
                            "model": {"type": "string"},
                        },
                    },
                },
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "flow_generate_video",
        "description": "Generate an Omni Flash video clip on Google Flow (uses Flow plan credits — always confirm cost with user first). Downloads 1080p when available and supports crash recovery via recover=true.",
        "inputSchema": {
            "type": "object",
            "required": ["out_path"],
            "properties": {
                "prompt": {"type": "string", "description": "Video prompt (required unless recover=true)"},
                "out_path": {"type": "string", "description": "Output mp4 path (e.g. out/clip_01.mp4)"},
                "start_image": {"type": "string", "description": "Optional start frame path (Frames mode)"},
                "end_image": {"type": "string", "description": "Optional end frame path (Frames mode)"},
                "ingredients": {"type": "array", "items": {"type": "string"}, "description": "Optional reference images (Ingredients mode)"},
                "duration": {"type": "integer", "description": "Clip length in seconds (4, 6, 8, or 10; default 8)"},
                "aspect": {"type": "string", "enum": ["9:16", "16:9", "1:1"], "description": "Aspect ratio (default 9:16)"},
                "recover": {"type": "boolean", "description": "If true, recover a previously submitted clip from .task without paying again"},
                "workdir": {"type": "string", "description": "Project folder where jobs/flow_project.json is stored (defaults to cwd)"},
            },
            "additionalProperties": False,
        },
    },
]


def run_cli(args, cwd=None, timeout=900):
    env = {**os.environ, "PYTHONUTF8": "1"}
    kw = {"creationflags": 0x08000000} if os.name == "nt" else {}
    r = subprocess.run(
        [sys.executable, FLOW_CLI] + args,
        cwd=cwd or os.getcwd(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=timeout,
        **kw,
    )
    out = (r.stdout or "").strip()
    err = (r.stderr or "").strip()
    text = "\n".join(x for x in (out, err) if x) or f"exit {r.returncode}"
    return r.returncode == 0, text


def call_tool(name, args):
    args = args or {}
    cwd = args.get("workdir") or os.getcwd()
    if name == "flow_check_session":
        ok1, t1 = run_cli(["check"], cwd=cwd, timeout=60)
        ok2, t2 = run_cli(["status"], cwd=cwd, timeout=60)
        return ok1, f"{t1}\n\n--- Browser status ---\n{t2}"
    if name == "flow_credits":
        return run_cli(["credits"], cwd=cwd, timeout=180)
    if name == "flow_guard_status":
        ok1, t1 = run_cli(["guard", "status"], cwd=cwd, timeout=30)
        n = int(args.get("log_lines") or 5)
        ok2, t2 = run_cli(["guard", "log", str(n)], cwd=cwd, timeout=30)
        return ok1 and ok2, f"{t1}\n\nRecent log:\n{t2}"
    if name == "flow_generate_image":
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tf:
            tf.write(args["prompt"].strip() + "\n")
            pf = tf.name
        try:
            cmd = ["image", args["out_path"], "--prompt-file", pf, "--model", args.get("model") or "Nano Banana 3",
                   "--aspect", args.get("aspect") or "9:16", "--resolution", args.get("resolution") or "1K"]
            for im in args.get("images") or []:
                cmd += ["--image", im]
            return run_cli(cmd, cwd=cwd, timeout=600)
        finally:
            try:
                os.remove(pf)
            except OSError:
                pass
    if name == "flow_generate_images_batch":
        tmpd = tempfile.mkdtemp(prefix="flowmcp_")
        try:
            jobs = []
            for idx, j in enumerate(args["jobs"]):
                pf = os.path.join(tmpd, f"p{idx}.txt")
                open(pf, "w", encoding="utf-8").write(j["prompt"].strip() + "\n")
                jobs.append({
                    "out": j["out"],
                    "prompt_file": pf,
                    "images": j.get("images") or [],
                    "aspect": j.get("aspect") or "9:16",
                    "resolution": j.get("resolution") or "1K",
                    "model": j.get("model") or "Nano Banana 3",
                })
            jf = os.path.join(tmpd, "batch.json")
            open(jf, "w", encoding="utf-8").write(json.dumps({"parallel": int(args.get("parallel") or 4), "jobs": jobs}, indent=2))
            return run_cli(["images", jf], cwd=cwd, timeout=1200)
        finally:
            import shutil
            shutil.rmtree(tmpd, ignore_errors=True)
    if name == "flow_generate_video":
        pf = None
        if args.get("prompt"):
            with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tf:
                tf.write(args["prompt"].strip() + "\n")
                pf = tf.name
        try:
            cmd = ["omni", args["out_path"], "--aspect", args.get("aspect") or "9:16", "--duration", str(int(args.get("duration") or 8))]
            if pf:
                cmd += ["--prompt-file", pf]
            if args.get("recover"):
                cmd += ["--recover"]
            if args.get("ingredients"):
                cmd += ["--ingredients"]
                for im in args["ingredients"]:
                    cmd += ["--image", im]
            else:
                if args.get("start_image"):
                    cmd += ["--image", args["start_image"]]
                if args.get("end_image"):
                    cmd += ["--end-image", args["end_image"]]
            return run_cli(cmd, cwd=cwd, timeout=1200)
        finally:
            if pf:
                try:
                    os.remove(pf)
                except OSError:
                    pass
    return False, f"Unknown tool: {name}"


def send(msg):
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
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
        elif method == "tools/list":
            send({"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}})
        elif method == "tools/call":
            p = req.get("params") or {}
            try:
                ok, txt = call_tool(p.get("name"), p.get("arguments"))
                send({"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": txt}], "isError": not ok}})
            except Exception as e:
                send({"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": f"Error: {e}"}], "isError": True}})
        elif mid is not None:
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}})


if __name__ == "__main__":
    main()
