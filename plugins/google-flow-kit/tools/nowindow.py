"""Suppress flashing console windows for child processes spawned on Windows.

Idempotent: safe to import multiple times. No-op on POSIX systems.
"""
import os
import subprocess

_PATCHED = False

if os.name == "nt" and not _PATCHED:
    _CREATE_NO_WINDOW = 0x08000000
    _CREATE_NEW_CONSOLE = 0x00000010
    _DETACHED_PROCESS = 0x00000008
    _SKIP_MASK = _CREATE_NO_WINDOW | _CREATE_NEW_CONSOLE | _DETACHED_PROCESS
    _orig_init = subprocess.Popen.__init__

    def _patched_init(self, *args, **kwargs):
        exe = ""
        cmd = args[0] if args else kwargs.get("args")
        if isinstance(cmd, (list, tuple)) and cmd:
            exe = str(cmd[0])
        elif isinstance(cmd, str):
            exe = cmd.split()[0].strip('"')
        exe_name = os.path.basename(exe).lower()
        flags = kwargs.get("creationflags", 0) or 0
        if exe_name not in ("chrome.exe", "brave.exe") and not (flags & _SKIP_MASK):
            kwargs["creationflags"] = flags | _CREATE_NO_WINDOW
        return _orig_init(self, *args, **kwargs)

    subprocess.Popen.__init__ = _patched_init
    _PATCHED = True
