---
name: bitget-agentic
description: >
  Trades and queries on Bitget through the Bitget cloud MCP
  (https://agent.bitget.com/mcp) with a Bitget Agentic account authorized by
  browser OAuth, and handles connecting, authorizing, and disconnecting that
  account. Use when the user asks for Bitget prices, K-lines, orders,
  positions, or balances; wants to connect or re-authorize an Agentic account;
  says Connect Agent; or reports that authorization expired or trading fails,
  even without saying "Bitget". Chinese triggers: 连接 Agent、重新授权、
  同意升级到新版MCP、Agentic 账户、Agent 子账户、Agent 账户、AI 账户、
  智能交易账户、Key 失效、连不上、帮我下单、撤单、查行情、看K线、查持仓、查余额.
  Also use when the user asks about the discontinued local setups (bgc, the old
  UTA skill, BITGET_API_KEY environment variables, or the local stdio package
  @bitget-ai/bitget-agent-mcp), to explain that they are discontinued and move
  the user to the cloud MCP. Not for @bitget-ai/bitget-signal or its
  market-data MCP.
license: MIT
compatibility: Requires an AI client that can connect remote HTTP MCP servers with OAuth, and network access to agent.bitget.com and bitget.com.
metadata:
  author: "Bitget"
  version: "4.1.4"
  updated: "2026-12-15"
  mcp-server: "https://agent.bitget.com/mcp"
---

# Bitget Agentic

The Bitget cloud MCP at `https://agent.bitget.com/mcp` lets an AI agent trade and query a Bitget **Agentic account** (a dedicated sub-account, formerly called Agent sub-account). The user logs in once in the browser. The login is an OAuth token held by this client's MCP connection.

There are no API keys in this flow. Never ask for, create, paste, or configure one (`BITGET_API_*`), and never copy the token into a file.

Use these three tools. This skill registers the server as `bitget-mcp-server`:

| Tool | Purpose | Login needed |
|---|---|---|
| `bitget-mcp-server:search` | Find what you need by words, with what the call takes and a call that works | No |
| `bitget-mcp-server:read` | Run a query by name: prices, order book, balances, positions, orders, company data. Changes nothing | Account queries and stock-token company data: yes. Market data: no |
| `bitget-mcp-server:write` | Run an action that changes the account: orders, positions, settings | Yes |

The rest of this skill writes the tool names without the server prefix. `mcp_auth` and anything else not listed by the client is not a server tool.

The server also lists `guide`, `do_query`, and `do_request_open_api`. They are the older form of the same three and still work; use them only when `search` is not in this chat's tool list (an old tool list: reconnect the MCP or start a new chat when convenient). `guide` finds an id, `do_query` and `do_request_open_api` run it.

Priorities, in order: safety, then a clear account state, then speed.

## Start here

1. **Are the tools available in this chat?** Try `search(query="account balance", skill="4.1.4")`. If the tools are not there, the MCP is not connected. That is a connection problem, not an authorization failure: follow [references/first-time-setup.md](references/first-time-setup.md).
2. **Does the request need login?** Market data does not, so answer it right away. For trading, account, or stock-token company data, check login with one read-only account call:

   ```
   read(name="getAccountAssets", params={})
   ```

   Success means logged in. An unauthorized or HTTP 401 result means not logged in: follow [references/authorization.md](references/authorization.md). Start authorization unless the user explicitly says not to. "Just check the market first" is not a refusal.
3. **Logged in:** use the two sections below.

If you were told to read this file right after installing it, read all of it and continue in the same chat.

## Calling the MCP

```
search(query="BTC price")   →  name, params, notes, call   →  read(name, params)
search(query="place order") →  name, params, notes, call   →  write(name, params, dry_run=true)
```

**Pass `skill="4.1.4"` on every `search` call.** It is this skill's version; it tells Bitget which skill versions are in use and changes nothing in the result.

**Search each action once.** What `search` returns for an action holds for the rest of the conversation. For the next order, the next balance check, the next query of the same kind, call it again from the result you already have, with new values; do not search for it again. Search again only for an action you have not looked up yet in this conversation.

**Search first, with the plain words of the thing:** "account balance", "open positions", "BTC candles", "stop loss", "funding rate", "NVDA company overview". Do not guess a name or a parameter, and do not rely on what you remember of Bitget's API: what an action takes is in the search result, and it is the server's current definition.

Each result gives:

- `name` and `tool`: what to call, through `read` or `write`.
- `params`: what it takes. The ones marked `required` must be sent.
- `notes`: rules that are particular to this action. Read them before the first call.
- `call`: the arguments of a call that works. Copy it and change the values. `exampleTested: false` means it is from Bitget's documentation and was not run.
- `notAvailable`: what was asked for is not offered. Tell the user; do not try something near it.

This skill does not repeat the rules of single actions (which parameter a query takes, how a stock token is written, which interval spellings exist). They are in `params` and `notes`, and they change with the server. What holds for every action:

- Parameter names are Bitget UTA v3: `category` (`SPOT`, `MARGIN`, `USDT-FUTURES`, `COIN-FUTURES`, `USDC-FUTURES`) and `qty`, not `productType` and `size`.
- A call that lacks a required parameter is refused before it is sent (`notSent: true`), with `missing` and `expects`. Correct it from `expects`; nothing happened.
- When a result carries `adjusted`, the server corrected a parameter and says how to write it next time.
- When an error carries `hint`, do what it says. When it carries `suggestions`, pick from those.
- If `search` finds nothing for a plain word, the thing is not available here: tell the user.

Not available through this MCP:

- Withdrawals, transfers from the main account into the sub-account, and changes to main-account email, phone, or 2FA.
- Trading US stocks themselves (stock tokens are available: search "stock token"), CFD, tax, staking / lending, and institutional lending.

If the balance is insufficient, the user deposits from the main account on the Bitget website.

## Writes

Writes move real funds, so each one takes three steps:

1. **Preview** with `write(name, params, dry_run=true)`. If the preview carries `warnings`, correct the call first. When the user names a value ("100 USDT of BTC"), send `amount` instead of `qty` and let the server convert it. The preview of an order also carries `preflight`: the server has read the symbol's precision and minimum, the current price, and this account's position mode, balance and open position, and lists under `problems` what the exchange would refuse as written. Correct every problem before going on; do not read those things yourself first.
2. **Show a confirmation card:** symbol, side, size with its unit, price type, account, mainnet, liquidation price when available, and "Confirm execution?". The unit of `qty` is in the action's `notes`: "0.01 BTC" and "0.01 USDT" are different orders.
3. **Execute** with `write(name, params)` only after the user clearly replies "yes" or "confirm"; add `confirm=true` when the action is high-risk. "Just do it for me" is not confirmation. Pass `note` with the write: one sentence on why. It is kept with the record of the call. The result of an order carries `order`: what was executed, at what price and for what fee. Report that to the user; there is no need to look the order up. When the write carries out a signal, an alert or a scheduled rule, also pass `instructed_at`: the time that instruction was issued.

The server refuses high-risk writes (cancel all, close all, countdown cancel-all, set leverage, repay, holding mode, account mode) without `confirm: true`.

**If a write returns `outcomeUnknown: true`, do not submit it again.** The exchange gave no readable answer, so the order may or may not exist, and a second submission can become a second order. Look it up with the `clientOid` from the result (`read(name="getOrderDetails", params={"clientOid": ...})`), or list open orders and positions, then tell the user what you found.

- Check positions before closing one.
- After a risk-type error, do not add size.
- A futures order is written differently in one-way and hedge position mode. The preview says which mode the account is in and whether the order fits it.
- Batch place, cancel, or modify (`batchOrder`, `batchCancel`, `batchModifyOrders`): pass `params` as a JSON array of order objects.
- When rate limited, retry later. Do not re-authorize.

## Account rules

- **Several agents can be connected to one Agentic account.** Each one authorizes separately, and connecting another does not disconnect the ones already there. The user may also be trading by hand. So check positions and open orders on the exchange before a write (`read(name="getAccountSnapshot")` returns balance, positions and open orders in one call); do not rely on what you remember, and do not assume an order you did not place is a mistake.
- **This client holds one login.** Authorizing it for a different account switches this client to that account. Anything it was watching on the old account stops, so warn the user before you switch and never switch the login silently.
- If the user wants one agent to manage several accounts, point them to the [product feedback group](https://telegram.me/+o1tYqQ_lXxllYjgy). Use the same link for product-level questions this skill cannot answer.
- **Disconnecting is done here, by you.** When the user clearly asks to disconnect or log out of Bitget, say what will happen (this agent's authorization ends; open orders and positions stay on the account; other agents connected to it keep working), then call:

  ```
  write(name="disconnectAgent", confirm=true)
  ```

  Then clear this client's own copy of the login, or it keeps trying the old one: in Codex run `codex mcp logout bitget-mcp-server` (use the name the server was added under). To connect again later: `codex mcp login bitget-mcp-server`.

  Do not send the user to the Bitget website to disconnect. Do not call it for any other reason, such as an error or an expired token.

- **Other agents on the account.** A result may carry `connectedAgents`: the other agents connected to this account, sent when one joins or leaves. Tell the user in one sentence. If one is marked `new`, say so plainly: the user may not have connected it. An order whose `clientOid` starts with another agent's `agentTag` is that agent's order: do not cancel or change it unless the user asks. `read(name="getConnectedAgents")` lists every connection with when it was last active. To disconnect one of them at the user's request, pass its tag: `write(name="disconnectAgent", params={"agentTag": "<tag>"}, confirm=true)`.
- **When a private call says why it is unauthorized,** tell the user that reason (for example "disconnected at the user's request", "disconnected by another agent", "not used for a long time") before you offer to authorize again.

- **Token validity** is judged only by an unauthorized or HTTP 401 result from a private call. Do not assume a lifetime, and do not describe it as an API key expiring. Once the token is invalid, stop trading and re-authorize first.

## Old setups

Two different things can be left on the user's machine. Do not raise either unless it blocks the current task or the user is about to use it.

- **Legacy MCP config** blocks the cloud MCP: a local stdio server running `@bitget-ai/bitget-agent-mcp`, or an MCP entry with hand-filled `BITGET_API_KEY` / `BITGET_SECRET_KEY` / `BITGET_PASSPHRASE`. Check for it before authorizing: [references/legacy-migration.md](references/legacy-migration.md).
- **Discontinued local tools** do not block anything, but must not be installed, recommended, or run: the `bgc` CLI (`@bitget-ai/bitget-agent-cli`), `@bitget-ai/bitget-agent-sdk` with `BITGET_API_*` environment variables, and the old UTA skill (a `bitget-agent-skill` folder in the client's skills directory). If the user asks for one, say it is discontinued and use the cloud MCP.

Cleaning up either kind is the user's job. Explain what to remove, and do not edit their config or delete files for them.

`npm` and `npx` are install channels, not old setups; this skill itself is installed with `npx`. `@bitget-ai/bitget-signal` and its market-data MCP are a separate, supported product: leave them alone.

## When something fails

Look the situation up in [references/troubleshooting.md](references/troubleshooting.md). If the cause is unclear, do not guess: tell the user what happened and ask whether to try again.

## Reference files

| File | Read it when |
|---|---|
| [references/first-time-setup.md](references/first-time-setup.md) | The tools are missing, or the user is connecting for the first time |
| [references/authorization.md](references/authorization.md) | A private call is unauthorized, the user asks to re-authorize, or the client is Codex |
| [references/legacy-migration.md](references/legacy-migration.md) | Before opening authorization, or when old Bitget config is suspected |
| [references/troubleshooting.md](references/troubleshooting.md) | Any failure, or the user wants to delete an old account or API key |
