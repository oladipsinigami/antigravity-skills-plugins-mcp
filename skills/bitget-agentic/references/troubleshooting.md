# Troubleshooting

Find the situation in the table and take the action. If nothing matches and the cause is unclear, do not guess: tell the user what happened and ask whether to try again.

## Failure table

| Situation | Action |
|---|---|
| The three server tools are missing | Connection problem: follow `first-time-setup.md` from "Check that the tools are available". Do not open authorization, install `@bitget-ai/bitget-agent-mcp`, or reinstall this skill |
| Not logged in, and the user wants to trade or query the account | Follow `authorization.md` |
| A private call returns unauthorized or HTTP 401, or this agent was disconnected | The token is invalid. Stop trading and follow `authorization.md` |
| The user cancelled, or the callback did not complete | Say "Authorization was not completed. Should I start again?" |
| A result carries `connectedAgents` | Tell the user who else is connected, and point out any marked `new`. Leave their orders alone ("Account rules" in `SKILL.md`) |
| The user asks to remove an agent they no longer use | `getConnectedAgents`, show the list with last activity, then `disconnectAgent` with that agent's `agentTag` and `confirm=true` after the user picks one |
| The user asks to disconnect or log out | `write(name="disconnectAgent", confirm=true)`, after telling them what it does ("Account rules" in `SKILL.md`). Do not send them to the Bitget website. In Codex, then run `codex mcp logout bitget-mcp-server` |
| Codex keeps saying the server needs authentication after a disconnect | Codex is still trying the old login. Run `codex mcp logout bitget-mcp-server`, then `codex mcp login bitget-mcp-server` to connect again |
| The flow finishes but a private call still says not logged in | Wait a few seconds and retry the read-only call once. If it still fails, run one fresh authorization round |
| Codex: the authorization link does not complete | The `codex mcp login` command that printed it is no longer running. Run it again and keep it running until the user finishes ("Codex notes" in `authorization.md`) |
| Selecting an existing account on the authorization page fails | The account was created by the old SDK or npm tools. The user creates a new account |
| Account list full | The user deletes a few unused old accounts, then creates a new one. Do not fall back to an old-SDK account |
| KYC incomplete | Wait for the user to finish KYC, then authorize |
| Device verification failed | Ask the user to confirm it is the same Bitget App account, then authorize again. This is not token expiry |
| Cannot reach bitget.com (timeout, `ECONNREFUSED`, `ENOTFOUND`, `fetch failed`) | "Network and proxy" in `authorization.md` |
| The authorization page returns JSON 422 and OAuth parameters such as `response_type`, `client_id`, `redirect_uri`, `state`, or `code_challenge` are missing | The web login redirect dropped the parameters; the MCP is fine. Run one fresh authorization round. If it repeats, the user clears the site's login state and tries again |
| The token exchange returns 403 with an HTML body | Usually a web firewall block, not an application error. Tell the user; do not treat it as an expired token |
| Rate limited | Retry later. Do not re-authorize |
| A call is refused with `notSent: true` and `missing` | A required parameter is absent. Nothing was sent. Add it from `expects` in the same result and call again |
| `Parameter ... cannot be empty` (40019) or `Parameter verification failed` (400172) | A parameter is missing, has an old name, or is in the wrong form. Compare the call with `expects` in the result, or with `search(query="<the action's name>")`. Do not re-authorize |
| `checkBDScale` / `checkScale` error on an order (40808) | `qty` has more decimals than the symbol allows. Read the precision with `getInstruments`, round down, preview again |
| `less than the minimum amount` (45110) | The order is below the symbol's minimum. Often `qty` was given in the wrong unit: a spot market buy takes quote coin. Tell the user the minimum; do not raise the size on your own |
| `The user must bind the phone or Google` (40016) | The user binds a phone number or Google Authenticator in their Bitget account security settings, then retries. You cannot do it for them |
| `Unknown action` | Use a name from the error's `suggestions`, or `search` for the thing in plain words. Do not guess again |
| `read` says the name "changes the account", or `write` says it "is a query" | The action belongs to the other tool: the message gives the call |
| `search` is not in the tool list, but `guide` is | This chat has an old tool list. The older tools still work (`guide`, then `do_query` or `do_request_open_api`); reconnect the MCP or start a new chat when convenient |
| A write returns `outcomeUnknown: true` | It may or may not have been executed. Do not submit it again. Look it up with the returned `clientOid` (`getOrderDetails`) or list open orders and positions, then tell the user what you found |
| A result has `retryable: true` (`upstreamUnreachable`, `upstreamTimeout`, `authUnavailable`) | Nothing changed. Retry in a few seconds. Do not re-authorize |
| Insufficient balance | The user deposits from the main account on the Bitget website |
| A risk-type error on an order | Report it. Do not add size |

Never work around a failure by installing the old stdio package or by asking the user to hand-fill an API key.

## Deleting an old API key or account

The cloud MCP flow has no API key to delete, and a key cannot be deleted on its own on the website. The user removes the whole Agentic account instead. You cannot delete it for them.

1. Get the account name with `getAccountAssets` or another read-only account call. If the user is not logged in, authorize first so they do not delete blindly. If you cannot find the name, say so; do not invent one.
2. Tell the user:

   > To remove the old API Key for account "{name}", you must first clear unfinished orders and transfer assets out, then manually delete this Agentic sub-account on the web. I cannot delete it for you.
