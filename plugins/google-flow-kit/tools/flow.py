#!/usr/bin/env python3
"""Google Flow Kit CLI: one entry point for check, signin, status, credits, image, images, omni, guard, stop.

Usage:
  python3 tools/flow.py check
  python3 tools/flow.py signin
  python3 tools/flow.py status
  python3 tools/flow.py credits
  python3 tools/flow.py image out/still.png --prompt-file example/prompt.txt [--model "Nano Banana 3"] [--aspect 9:16] [--resolution 1K] [--image ref.png]
  python3 tools/flow.py images example/batch.json [--dry-run]
  python3 tools/flow.py omni out/clip.mp4 --prompt-file prompt.txt --image start.png [--end-image end.png] [--duration 8] [--aspect 9:16] [--recover]
  python3 tools/flow.py guard [status|resume|log 15]
  python3 tools/flow.py stop
"""
import os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def check():
    ok = True
    print(f"Python:          {sys.version.split()[0]} ({sys.executable})")
    if sys.version_info < (3, 10):
        print("  ! Need Python 3.10+ (3.12 recommended)")
        ok = False

    py_cmd = "python" if os.name == "nt" else "python3"
    # browser-harness
    bh_cands = [
        os.path.expanduser("~/.local/bin/browser-harness.exe"),
        os.path.expanduser("~/.local/bin/browser-harness"),
        os.path.join(os.environ.get("APPDATA", ""), "uv", "tools", "browser-use", "Scripts", "browser-harness.exe"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "uv", "tools", "browser-use", "Scripts", "browser-harness.exe"),
    ]
    bh = shutil.which("browser-harness") or next((p for p in bh_cands if p and os.path.exists(p)), None)
    if bh:
        print(f"browser-harness: OK ({bh})")
    else:
        print("browser-harness: MISSING -> install with: uv tool install --python 3.12 browser-use")
        ok = False

    # Pillow (optional, needed for JPG->PNG conversion when saving .png)
    try:
        import PIL  # noqa: F401
        print("Pillow:          OK")
    except ImportError:
        print("Pillow:          optional (needed only if saving .png from .jpg; pip install pillow)")

    # Browser binary
    import flowchrome
    try:
        b = flowchrome.chrome()
        print(f"Browser:         OK ({b})")
    except SystemExit as e:
        print(f"Browser:         MISSING ({e})")
        ok = False

    # Profile + sign-in state
    prof = flowchrome.PROFILE
    signed_hint = os.path.exists(os.path.join(prof, "Default", "Cookies")) or os.path.exists(os.path.join(prof, "Default", "Network", "Cookies"))
    print(f"Profile:         {prof} ({'cookies present' if signed_hint else f'not signed in yet -> run: {py_cmd} tools/flow.py signin'})")

    # Guard status
    import flowguard as FG
    print(FG.guard_line())

    if ok and signed_hint:
        print("\nREADY")
    elif ok:
        print(f"\nALMOST READY: run `{py_cmd} tools/flow.py signin` once to sign in to flow.google.com.")
    else:
        print(f"\nNOT READY: fix the items above, then run `{py_cmd} tools/flow.py check` again.")
        sys.exit(1)


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help", "help"):
        print(__doc__)
        return
    cmd, rest = args[0], args[1:]
    if cmd == "check":
        check()
    elif cmd in ("signin", "start", "stop", "status", "show", "hide"):
        subprocess.run([sys.executable, os.path.join(HERE, "flowchrome.py"), cmd] + rest, check=False)
    elif cmd == "guard":
        subprocess.run([sys.executable, os.path.join(HERE, "flowguard.py")] + (rest or ["status"]), check=False)
    elif cmd == "resume":
        subprocess.run([sys.executable, os.path.join(HERE, "flowguard.py"), "resume"], check=False)
    elif cmd in ("image", "images", "omni", "videos", "credits", "omni-scan"):
        r = subprocess.run([sys.executable, os.path.join(HERE, "flowgen.py"), cmd] + rest)
        sys.exit(r.returncode)
    else:
        print(f"Unknown command: {cmd}\n")
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
