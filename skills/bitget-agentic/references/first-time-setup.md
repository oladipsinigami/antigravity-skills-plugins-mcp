# First-time setup

## Contents

- 1. Install the skill
- 2. Register the cloud MCP
  - Apps where you cannot add the server yourself (ChatGPT and dots, Claude, Grok Bot, others)
  - Agents you run yourself, and custom apps (OpenClaw, Hermes Agent)
  - When you are not on the user's computer
- 3. Check that the tools are available
- 4. Check for legacy MCP config
- 5. Authorize and verify

Follow this when `search`, `read`, and `write` are not available in the chat, or the user is connecting a Bitget Agentic account for the first time. Stay in the current chat unless step 3 says a new session is needed.

```
Setup progress:
- [ ] 1. Skill installed and read
- [ ] 2. Cloud MCP registered in this client
- [ ] 3. search() works in this chat
- [ ] 4. Legacy MCP config checked
- [ ] 5. Authorized and verified
```

## 1. Install the skill

Skip this step if you are already reading this file from an installed `bitget-agentic` skill.

```bash
npx @bitget-ai/bitget-agent-skill@latest --target all
```

Read the `SKILL.md` path the installer prints, in full, yourself. Do not ask the user to open it. Keep `@latest`: versions before 4.0.0 install a discontinued skill by default.

Check the installer's summary line. A target marked `✗` was not installed, so that client will not see the skill. This happens when a sandbox blocks writing to the home directory (Codex reads `~/.agents/skills`). Run the command again with permission to write there, or tell the user which client is missing the skill and the command to run themselves.

## 2. Register the cloud MCP

There is one address: `https://agent.bitget.com/mcp`. Register it yourself, under the server name `bitget-mcp-server`. Do not change the domain and do not configure `BITGET_API_*`.

**Claude Code**

```bash
claude mcp add -s user bitget-mcp-server --transport http https://agent.bitget.com/mcp
```

Claude Code loads the server when the next session starts (step 3).

**Cursor** — merge this into `~/.cursor/mcp.json`. Keep the servers already there; do not overwrite the file. The key is `CLIENT_ID`, uppercase. Use exactly `cursor` as its value, so the connection is recognized as Cursor.

```json
{
  "mcpServers": {
    "bitget-mcp-server": {
      "url": "https://agent.bitget.com/mcp",
      "auth": { "CLIENT_ID": "cursor" }
    }
  }
}
```

**Codex (CLI and desktop)**

```bash
codex mcp add bitget-mcp-server --url https://agent.bitget.com/mcp --oauth-client-id codex
```

Nothing else needs to be configured. Recent Codex versions start the login right away as part of this command: if a link is printed and the browser opens, that is the login from step 5, so let it finish and do not start another. Codex loads the server when the next session starts (step 3); the login can be done before that.

**Other clients**

If the client lets you add an MCP server yourself (a command or a config file), register the same address its way; "Agents you run yourself, and custom apps" below has what the server needs and two examples. If only the user can add it, follow the next section.

### Apps where you cannot add the server yourself

Cloud assistants and many custom agent apps keep their MCP servers in settings only the user can change. That is normal. It is not an error and not a reason to send the user to another app.

Say it in one sentence, give the steps for this app as a numbered list, and say what happens next. Use this shape:

> I can't add Bitget to this app myself. It takes you about a minute:
> 1. …
> 2. …
>
> A Bitget page will open: log in, pick or create an Agentic account, and approve. You will never be asked for an API key. When it's done, send me any message and I'll show your balance.

| App | Steps to give the user |
|---|---|
| ChatGPT, dots | Open chatgpt.com/plugins. Select **+**, then **Add custom MCP server**. Name it Bitget and enter `https://agent.bitget.com/mcp`. Configure authentication and continue past the notice. Select **Create as a plugin**, install it, then start a new chat and pick it with `@`. |
| Claude | Open **Customize > Connectors**. Select **+ Add**, then **Add custom connector**. Enter the name and `https://agent.bitget.com/mcp`, then **Continue** twice. Choose **Sign in now** and **Use Claude's published identity**, then **Add**. In a chat, select **+**, then **Connectors**, and switch Bitget on. On Team and Enterprise plans an Owner adds it first under **Organization settings > Connectors**; members then select **Connect**. |
| Grok Bot | Try adding it yourself first: a Bot can add an MCP server by URL. Otherwise, in the desktop app: **Connect apps**, **Add a custom connector**, type **Remote HTTPS**, the address, **Add plugin**, then **Authorize**. |
| Any other app | Find where it lists MCP servers, connectors, plugins, integrations or tools. Add a custom or remote server with the address. If it asks: transport is Streamable HTTP (often shown as "http"), authentication is OAuth, client ID and secret stay empty. |

These steps were checked against each vendor's documentation on 2026-11-25. If the app's screens differ, describe what you see there and keep the same order: add the address, sign in, start a new chat.

If the app has no place to add a remote MCP server with OAuth, it cannot connect. Say so plainly. There is no API key or token to paste instead.

### Agents you run yourself, and custom apps

What this server needs from a client, whatever it is called:

- A remote MCP server over Streamable HTTP at `https://agent.bitget.com/mcp`.
- OAuth sign-in with PKCE, started by the client when a call answers 401.
- Nothing pre-registered: the client can register itself, or present its own client-ID address. Callbacks to `http://127.0.0.1`, `http://localhost` and `https` addresses are all accepted.

**OpenClaw**

```bash
openclaw mcp add bitget-mcp-server --url https://agent.bitget.com/mcp --transport streamable-http
openclaw mcp login bitget-mcp-server
```

**Hermes Agent** — add this to `~/.hermes/config.yaml`, then log in from a terminal. The terminal waits five minutes; reloading inside a chat waits only thirty seconds, which is rarely enough.

```yaml
mcp_servers:
  bitget-mcp-server:
    url: "https://agent.bitget.com/mcp"
    auth: oauth
```

```bash
hermes mcp login bitget-mcp-server
```

### When you are not on the user's computer

If you run on a remote server, container, SSH session, or cloud workspace, this is the most common reason a connection never completes. After the user approves, their browser redirects to `http://127.0.0.1` or `http://localhost`, which is on your remote machine rather than the user's browser.

**Prefer native no-browser CLI login** (do not ask the user to paste an authorization callback URL into chat history when the CLI supports native remote input — the callback URL carries a short-lived authorization code and `state`):

- **Claude Code:** run `claude mcp login bitget-mcp-server --no-browser` in an interactive terminal and let the user complete the CLI's native prompt.
- **Codex:** run `codex mcp login --no-browser bitget-mcp-server` in an interactive terminal and enter the finished redirect URL directly at Codex's prompt (see `authorization.md`).
- **Hermes Agent:** run `hermes mcp login bitget-mcp-server` in a terminal and enter the callback directly at its login prompt.
- **OpenClaw:** run `openclaw mcp login bitget-mcp-server --callback-url '<address>'` in a terminal.
- **Other clients without native `--no-browser`:** forward the client's local callback port over SSH (`ssh -L <port>:127.0.0.1:<port> ...`) before opening the authorization link, or use the client's documented remote OAuth flow.

Before the user approves in a `--no-browser` flow, tell them:

> After you approve on Bitget, your browser will land on a `localhost` page that cannot load — that is expected. Copy the full URL from the browser address bar and paste it into the CLI prompt (not into chat) within ten minutes.

If more than ten minutes passed, start the login again and use only the new link.

## 3. Check that the tools are available

Call `search(query="account balance")` in this chat.

- **Cursor and most other clients** load a newly registered server right away.
- **Claude Code and Codex** load it when the next session starts. If you registered the server in this session, the tools will not appear here. First do what does not need them: step 4, and in Codex also the login from step 5. Then ask the user to start a new session and send "continue the Bitget setup". In the new session, start again from this step.

If the tools are missing in a session that started after the server was registered:

1. The usual cause is legacy MCP config left in the same client. Run the check in `legacy-migration.md`, explain what you found, and guide the user through removing it. Do not just say "check again".
2. Only when there is no legacy config and the tools are still missing, ask the user to open a new chat and send:

   ```
   I added https://agent.bitget.com/mcp to my MCP config, but this chat still cannot call search / read / write. Check whether an old @bitget-ai/bitget-agent-mcp server or a local MCP with hand-filled API keys is still configured. If so, tell me how to remove it, then confirm the new connection.
   ```

Missing tools are a connection problem. Do not open authorization, install `@bitget-ai/bitget-agent-mcp`, or reinstall this skill to fix them.

## 4. Check for legacy MCP config

Run the check in `legacy-migration.md` before opening authorization, even when the tools are already available.

## 5. Authorize and verify

Follow `authorization.md`. Setup is complete only when a read-only account call succeeds; finishing the web page is not enough.

Then return to `SKILL.md` for trading and queries.
