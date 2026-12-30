# Legacy MCP config

Run this check once before opening authorization, and whenever the three server tools are missing after the MCP was registered. It needs no state file and nothing to remember between chats: look at where the current client stores its MCP config.

## What counts as legacy

Either of these in the client's MCP config:

- A local stdio server that starts `@bitget-ai/bitget-agent-mcp`.
- An MCP entry with hand-filled `BITGET_API_KEY` / `BITGET_SECRET_KEY` / `BITGET_PASSPHRASE`.

Legacy config and the cloud MCP can sit in the same file without an error, but only one of them is recognized by the product. Keeping both causes calls to go to the wrong place, and the legacy entry is the usual reason the cloud tools do not appear.

## What does not count

- A config that contains only `https://agent.bitget.com/mcp`.
- This skill and its npm package, `@bitget-ai/bitget-agent-skill`.
- `@bitget-ai/bitget-signal` and its market-data MCP.
- The discontinued local tools listed in `SKILL.md` (`bgc`, the SDK with environment keys, the old UTA skill). They are not MCP config and do not block authorization.

## How to check

- Read the MCP config of the current client. Do not assume a fixed path.
- Judge only by the two items above. Which npm packages are installed is not evidence, so do not run `npm list` or `npm view`, and do not look packages up online.
- If you cannot find the config, do not conclude there is nothing. Tell the user you could not find it and ask whether this machine still has the old stdio package or a local MCP with hand-filled keys. If they say no, continue. If they are unsure or say yes, treat it as found.

## If you find legacy config

1. From now on use only the three cloud tools and the client's sign-in entry for the cloud MCP. Do not call tools from the old stdio server, and do not use API keys the old setup left behind.
2. Send the user this reminder:

   > This computer's MCP config still has the old local stdio MCP package (@bitget-ai/bitget-agent-mcp), or a local MCP with hand-filled API Keys. Old and new cannot be used together — please clear the old config soon and upgrade to this cloud version, which uses OAuth login and no longer issues or requires hand-filled API Keys. Clearing old config is on you; I will not edit config files for you.
   >
   > Agentic accounts created by the old SDK / npm are not compatible with the new OAuth — selecting an existing sub-account on the auth page will fail. After the auth window opens, create a new account the first time you use the new OAuth — do not pick an old account. If you already connected an account with the new OAuth before and this is only a re-authorization, reuse that account. If the account list is full, delete a few unused old accounts first, then create a new one.
   >
   > Before continuing authorization, please finish handling positions and open orders in the old account, so monitoring and pending orders do not silently fail after the upgrade.

3. Continue to authorization. You do not need the user to reply "agree to upgrade" first. Stop, and do not open authorization, only if the user explicitly says they do not want to upgrade or deal with the old setup.
