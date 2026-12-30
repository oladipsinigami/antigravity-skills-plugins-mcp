# Antigravity Skills, Plugins & MCP Backup (Private)

Private backup of my local Antigravity customization setup—copied from live directories without touching the active installation.

## Contents

### `skills/` — 19 standalone skills
Copied from `~/.gemini/config/skills/`:
- `animejs`, `bitget-agentic`, `cinematic-documentary-director`, `cinetic-studio`, `competition`, `deep-research`, `documentary-researcher`, `emotional-voice-scripting`, `gemini-frontend-design`, `hook-and-retention-architect`, `logo-design`, `multimodal-triage`, `project-demo-video`, `research-visuals`, `studio-kickoff-and-swarm`, `studio-multimodal-qa`, `video-editing-craft`, `visual-asset-sourcer`, `youtube-strategist`

### `plugins/` — 16 plugins
Copied from `~/.gemini/config/plugins/`:
- **Custom / Local (6)**: `agent-skills` (100+ bundled skills), `audacity-audio` (with generated `requirements.txt`), `craft-flow`, `fish-audio`, `google-flow-kit`, `video-tools`
- **Marketplace (10)**: `android-cli-plugin`, `canva`, `chemistry`, `gcalendar`, `gdrive`, `genomics`, `gslides`, `science-overview`, `scientific-literature`, `vercel-plugin`

### `mcp/` — MCP configurations & local custom server
- `mcp/mcp_config.json` — copy of `~/.gemini/config/mcp_config.json`
- `mcp/config.json` — copy of `~/.gemini/config/config.json`
- `mcp/wikimedia-mcp/server.py` + `requirements.txt` — local custom Wikimedia Commons & Openverse MCP server

### External MCP servers referenced in `mcp/mcp_config.json`
These are not vendored in this repo because they are hosted/packaged externally:
- `youtube`: https://github.com/Promethic-Labs/youtube-mcp (local clone at commit `d1a47cc`)
- `broll`: `uvx --from git+https://github.com/edigeh/broll-mcp broll-mcp`
- `blender`: `uvx mcp-for-blender`

## Security & Exclusions

- **Excluded dependencies/caches**: `.venv/`, `venv/`, `node_modules/`, `__pycache__/`, `*.pyc`, `*.pyo` (e.g., ~92 MB `.venv` in `audacity-audio` and `.venv` in `wikimedia-mcp`). Exact Python package versions are captured in:
  - `plugins/audacity-audio/requirements.txt`
  - `mcp/wikimedia-mcp/requirements.txt`
- **Excluded runtime files**: `plugins/google-flow-kit/batches/`, `mcp_oauth_tokens.json`, `*.lock`, `.env`, `.env.*`
- **Redacted secrets** (live local source files are untouched):
  - `plugins/fish-audio/mcp_config.json`: `FISH_API_KEY` replaced with `<YOUR_FISH_API_KEY>`
  - `plugins/gcalendar/auth.json`, `plugins/gdrive/auth.json`, `plugins/gslides/auth.json`: Google OAuth `clientSecret` replaced with `<REDACTED_REINSTALL_FROM_MARKETPLACE>`

## Re-sync & Push Future Changes

From PowerShell in this repository:

```powershell
.\sync.ps1
git add -A
git commit -m "Sync Antigravity skills, plugins, and MCP configs"
git push
```

## Restore on a New Machine

1. Copy `skills/` to `%USERPROFILE%\.gemini\config\skills\`.
2. Copy custom plugins (`agent-skills`, `audacity-audio`, `craft-flow`, `fish-audio`, `google-flow-kit`, `video-tools`) to `%USERPROFILE%\.gemini\config\plugins\`.
3. Reinstall marketplace plugins (`android-cli-plugin`, `canva`, `chemistry`, `gcalendar`, `gdrive`, `genomics`, `gslides`, `science-overview`, `scientific-literature`, `vercel-plugin`) via the Antigravity Plugins Manager so OAuth configs and credentials are fresh.
4. Set your real `FISH_API_KEY` in `%USERPROFILE%\.gemini\config\plugins\fish-audio\mcp_config.json`.
5. Recreate Python virtual environments:
   - `python -m venv %USERPROFILE%\.gemini\config\plugins\audacity-audio\.venv` then `pip install -r plugins\audacity-audio\requirements.txt`
   - `python -m venv %LOCALAPPDATA%\Programs\wikimedia-mcp\.venv` then `pip install -r mcp\wikimedia-mcp\requirements.txt`
   - Copy `mcp\wikimedia-mcp\server.py` to `%LOCALAPPDATA%\Programs\wikimedia-mcp\server.py`
6. Clone `https://github.com/Promethic-Labs/youtube-mcp` (commit `d1a47cc`) to `%LOCALAPPDATA%\Programs\youtube-mcp`, build it, and restore `mcp\mcp_config.json` to `%USERPROFILE%\.gemini\config\mcp_config.json` (adjusting paths if your Windows username differs).
