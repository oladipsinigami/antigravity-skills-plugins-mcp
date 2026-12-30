---
name: google-flow-kit
description: "Generate $0 Nano Banana 3 stills (single or 4x parallel) and 1080p Omni Flash video clips on Google Flow via the local Windows headless browser connector (`google-flow` MCP server or CLI). Use whenever the user asks to generate images or videos with Google Flow Kit, check Flow credits, check Flow guard status, batch stills, or recover an unfinished Flow clip."
---

# Google Flow Kit (Windows)

Local headless CLI and stdio MCP connector driving your own signed-in Google Flow account (`flow.google.com`) through an isolated browser profile (`%USERPROFILE%\.google-flow-kit\FlowChrome`) on CDP port `9333`. Coexists cleanly with `craft-flow` and never touches your personal Chrome profile.

## MCP Tools (`google-flow` server)

Always pass `workdir` set to the active workspace folder when generating outputs so `jobs/flow_project.json` and `spend.jsonl` stay inside that project.

| Tool | Purpose |
|---|---|
| `flow_check_session` | Check `browser-harness`, isolated browser, Google Flow sign-in status, and anti-flag guard |
| `flow_credits` | Read signed-in Google Flow plan credits (+ reset date) and backup AI credits |
| `flow_guard_status` | Show rolling hourly/daily counts, cooldown pauses, and recent log lines |
| `flow_generate_image` | Generate one `$0` Nano Banana 3 still (`1K` or `2K`, optional reference `images`) |
| `flow_generate_images_batch` | Generate up to 4 `$0` stills side by side in one headless tab |
| `flow_generate_video` | Generate an Omni Flash clip (paid Flow credits; Frames or Ingredients mode, 1080p download, `recover=true` supported) |

## Windows CLI

Use the explicit Python 3.12 executable (avoid `python3`, which can resolve to the Windows Store stub):

```powershell
$py = "C:/Users/USER/AppData/Local/Programs/Python/Python312/python.exe"
$cli = "C:/Users/USER/.gemini/config/plugins/google-flow-kit/tools/flow.py"

# Check setup, browser, and guard status
& $py $cli check

# One-time Google Flow sign-in (opens a normal window, sign in, close it)
& $py $cli signin

# Check live browser sign-in status / credits / guard
& $py $cli status
& $py $cli credits
& $py $cli guard status

# Generate one $0 Nano Banana 3 still (9:16, 1K)
& $py $cli image out/still.png --prompt-file prompt.txt --model "Nano Banana 3" --aspect 9:16 --resolution 1K

# Generate up to 4 stills in parallel
& $py $cli images batch.json

# Generate an Omni Flash video clip (paid Flow credits — confirm first!)
& $py $cli omni out/clip.mp4 --prompt-file prompt.txt --image start.png --duration 8 --aspect 9:16

# Recover a clip after a failed download (free, never billed twice)
& $py $cli omni out/clip.mp4 --recover

# Stop background browser (or show/hide window when headless is off)
& $py $cli stop
& $py $cli show
& $py $cli hide
```

## Standing Rules

1. **Stills are `$0` (0 Flow credits)**: Nano Banana 3 / 2.1 / 2 Lite stills cost 0 credits on Google AI Pro/Ultra. The driver verifies `0 credits` in the UI before submitting and aborts if a sticky setting would charge credits.
2. **Always confirm before paid video clips**: Omni Flash video clips spend Flow plan credits (e.g., 4/6/8/10s = 7/10/12/15 credits on 1.1 Flash, or 3 credits/s on 1.2 Flash). Always state the model, count, duration, aspect ratio, and approximate credit cost and wait for the user's explicit confirmation before running `flow_generate_video` or `omni`.
3. **Never double-charge a clip**: If an Omni job fails after submission, `<out>.task` remains on disk. Run with `recover=true` (`--recover`) to pull the finished tile for free — never delete `.task` blindly or resubmit a duplicate.
4. **Respect the anti-flag guard**: If `flowguard.py` pauses Flow after an `"unusual activity"` flag or usage limit, report the reason and wait time. Never disable the guard or run `resume` unless the user explicitly asks.
5. **Never ask for passwords or cookies**: Sign-in happens locally inside the isolated browser window via `flow.py signin`.
6. **Windows browser modes**: Runs in true headless mode (`--headless=new`, `"win_headless": true` in `config.json`) by default with zero windows and silent child processes (`nowindow.py`). If Flow pushes back with flags or you want to watch a job, run `flow.py stop` and set `ADSTUDIO_FLOW_HEADLESS=0` (or `"win_headless": false` in `C:\Users\USER\.gemini\config\plugins\google-flow-kit\config.json` to switch to the off-screen window mode).
7. **Policy-safe prompts**: Avoid wording like "TV broadcast / news studio" which can trigger reputational-risk refusals; use "studio desk" or "podcast room" instead.
8. **Coexistence with `craft-flow`**: Uses its own isolated profile `%USERPROFILE%\.google-flow-kit\FlowChrome` on port `9333` and does not share cookies or browser state with Craft Flow or your personal Chrome.
