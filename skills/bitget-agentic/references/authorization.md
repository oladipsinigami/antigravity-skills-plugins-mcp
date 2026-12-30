# Authorization

Follow this when a private call returns unauthorized or HTTP 401, when the user asks to connect or re-authorize, or when the client is Codex.

## Contents

- Sequence
- Opening authorization, by client
- On the authorization page
- Client ids
- Codex notes
- Network and proxy

## Sequence

1. **Check for legacy MCP config** (`legacy-migration.md`). If you find any, send the reminder from that file and carry on. Stop only if the user explicitly says they do not want to upgrade.
2. **Warn the user if this client is already logged in:** authorizing switches this client to the account they pick. If that is a different account, ask them to deal with what this client was managing on the old one first.
3. **Open authorization** from the client, as described below. Tell the user a browser window will open and that no API key is involved. Never fill in passwords for them.
4. **Verify** with `read(name="getAccountAssets", params={})`. Finishing the web page is not proof of login. If the first attempt says `Authentication required`, wait a few seconds and retry once.
5. **Tell the user:**

   > Authorization complete. An API Key will not be sent to you. Login state stays on the cloud MCP connection — you do not need to hand me any secret. You can ask me to check your Bitget wallets, run a live market check, or review recent trades whenever you're ready.

## Opening authorization, by client

The client opens authorization, not you. The client generates the request and receives the callback, so a link you assemble yourself cannot complete. Use any link exactly as the client or tool returns it, and never change the Bitget domain or the `redirect_uri`.

- **Cursor:** use the client's `mcp_auth` entry for this MCP (Connect / Authenticate). `mcp_auth` belongs to the client; it is not a server tool, so do not `tools/call` it on the server. Run one round only and do not click Authenticate repeatedly. The user logs in on the tab that just opened. If the page shows "Authorization session ended" while the callback URL already contains `code`, that session was invalidated: start one fresh round.
- **Codex:** run `codex mcp login bitget-mcp-server`. See "Codex notes" first.
- **Claude Code:** run `claude mcp login bitget-mcp-server` (or `claude mcp login bitget-mcp-server --no-browser` on a remote/headless machine) in an interactive terminal, or trigger a private read such as `getAccountAssets` so the client starts OAuth.
- **Clients with no sign-in entry:** make one private read-only call such as `getAccountAssets`. The 401 response makes the client start its own MCP login. If nothing happens, ask the user to sign in to this server in the client's MCP settings.
- **Apps where the user added the server in settings** (ChatGPT and dots, Claude, Grok Bot): the sign-in is on that entry (Connect, Authorize or Authenticate), or starts by itself on the first account call. If the server is not added yet, see "Apps where you cannot add the server yourself" in `first-time-setup.md`.
- **You are on a different machine than the user's browser:** see "When you are not on the user's computer" in `first-time-setup.md` before the user starts.

A client without `mcp_auth` is not disconnected. If the three server tools are present, only authorization is missing.

If no window opens but a link is returned, open it with whatever this environment uses to open a browser. If that also fails, send the link exactly as returned and say that this environment cannot open a window.

## On the authorization page

- **First authorization:** the user creates a new Agentic account. Accounts created by the old SDK or npm tools cannot be selected: choosing one fails, and Codex reports `invalid_request`.
- **Re-authorization:** an account created or connected through this flow before can be reused, including one that another agent is connected to. Both agents then work on it.
- **Account list full:** the user deletes a few unused old accounts, then creates a new one. Do not fall back to an old-SDK account.

## Client ids

Any client that supports MCP with OAuth can connect; it does not have to be on a list. Do not tell the user their client is unsupported because it is missing here. Where a client lets you set its client id, use the one below, so Bitget recognizes the client:

| Client | `client_id` | How it is set |
|---|---|---|
| Claude Code | `https://claude.ai/oauth/claude-code-client-metadata` | Automatic |
| Claude / Duet | `https://claude.ai/oauth/mcp-oauth-client-metadata` | Automatic |
| ChatGPT / Dot | `https://chatgpt.com/oauth/client.json` | Automatic |
| Cursor | `cursor` | `"auth": {"CLIENT_ID": "cursor"}` in `mcp.json` |
| Cursor (no `CLIENT_ID` set) / Grok Bot | `https://cursor.com/oauth/mcp-client.json` | Automatic |
| OpenAI Codex | `codex` | `--oauth-client-id codex` |
| Meta Muse | `muse` | The client's OAuth client id setting |
| MiniMax Code | `minimax` | `"auth": {"CLIENT_ID": "minimax"}` in `mcp.json` |

A client that is not in the table presents its own id or registers itself; nothing needs to be set by hand.

Keep the id the same from one authorization to the next, so the connection is recognized as the same client each time.

## Codex notes

These apply to Codex CLI and the Codex desktop app only. They are the standard path; if the real situation differs (version, proxy, config path), diagnose and adapt, because the goal is a working connection.

- **Version:** Codex 0.147 or later (`codex --version`). Upgrade first if it is older.
- **Register:**

  ```bash
  codex mcp add bitget-mcp-server --url https://agent.bitget.com/mcp --oauth-client-id codex
  ```

  No callback setting is needed. If `~/.codex/config.toml` already has `callback_url` and `callback_port` for this server, leave them; they still work.

  Recent Codex versions start the login as part of `add`: the command prints the authorization link, opens the browser, and waits. If it does, that is the login. Let it finish and do not start another one, because a new login makes the first link useless.
- **Login** (when `add` did not start one, or to log in again):

  ```bash
  codex mcp login bitget-mcp-server
  ```

  The command prints the link, opens the browser, and waits for the callback. The link works only while the command is waiting, and Codex stops waiting after about five minutes. So keep the command running, tell the user to approve now, and if it times out, run it again and use the new link. Behind a proxy, prefix it with `HTTPS_PROXY=<proxy> HTTP_PROXY=<proxy>`.
- **One link at a time.** Every login makes a new link and the earlier ones stop working, but they look the same. If the user retries, ask them to close older Bitget authorization tabs and use only the newest link.
- **No browser on this machine** (remote or headless):

  ```bash
  codex mcp login --no-browser bitget-mcp-server
  ```

  It prints the link and then asks for the address the browser ends on. Give the user the link. After they approve, their browser lands on an address that starts with `http://127.0.0.1:` or `http://localhost:` and may not load, because the callback is meant for this machine. Ask them to enter that full address directly at the CLI prompt (avoid pasting it into chat transcripts). Run the command in an interactive terminal.
- **On the page:** "Create a new Agentic account" → tick the agreement boxes → Authorize.
- **New session:** Codex loads a newly registered server when the next session starts. `codex mcp list` shows whether the server is registered and logged in. After a first-time setup, ask the user to start a new session before trading.
- **Desktop app:** it shares `~/.codex/config.toml` and the login state with the CLI. After one CLI login the app shows connected, with no extra click.

## Network and proxy

The authorization page and the callback both need to reach bitget.com. On a timeout, `ECONNREFUSED`, `ENOTFOUND`, a network or `fetch failed` error, or when the user says Bitget will not open, check the network before treating it as an authorization failure.

1. Look for a proxy that is already active in this environment. Do not assume a port or a config file.
2. If there is one, route through it and open authorization again.
3. If there is none, ask the user to turn one on, wait for them to confirm, then authorize.

Do not have the user click Allow again and again without checking the network first.
