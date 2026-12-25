# Agents with no authentication, over Direct Line

For a standard-harness agent set to **No authentication** (Settings > Security > Authentication). csevals talks to
it the way a website's chat does: through Direct Line 3.0, with a token for one chat. Nothing signs in as a user,
so the agent sees a new anonymous user in every chat. Examples: `examples\policy` and `examples\classic`.

## Which method

| Settings > Security > Web channel security | `[auth] method` | Where the token comes from |
|---|---|---|
| "Require secured access" off | `directline_token_endpoint` | The agent's token endpoint: Channels > Native app (it was called Mobile app) > Token Endpoint. |
| "Require secured access" on | `directline_secret` | Secret 1 or Secret 2 on the same page, which csevals exchanges for one chat's token. |

Turning "Require secured access" on or off can take up to two hours to work. Publish the agent before testing it:
Direct Line talks to the published version only.

If the Native app channel is not offered (it needs a premium licence in some tenants), the token endpoint can be
built from the environment id and the agent's schema name, as `docs\test-agents.md` explains for wave 1.

## agent.toml

```toml
[connection]
transport = "directline"
token_endpoint = "env:MY_AGENT_TOKEN_ENDPOINT"
region = "auto"            # find the agent's Direct Line host from its environment
turn_timeout_s = 60

[auth]
method = "directline_token_endpoint"
```

With a secret, use `method = "directline_secret"` and `secret = "env:MY_AGENT_DIRECTLINE_SECRET"` in `[auth]`.
A secret alone can't tell csevals the agent's region: keep `token_endpoint` with `region = "auto"`, or set
`region` to the Direct Line host, like `region = "europe.directline.botframework.com"`.

## Least access, and keeping it safe

- A token endpoint needs no identity at all, but anyone who finds it can chat with the agent. Use it only for test
  agents without private data.
- A secret goes only into `.env` or a pipeline's secret variable. Copilot Studio gives two secrets that both
  work, so you can swap to the other one and then regenerate the first.

## Try it

```powershell
.\.venv\Scripts\csevals new my-dl-agent --auth directline_token_endpoint
.\.venv\Scripts\csevals doctor examples\classic
.\.venv\Scripts\csevals check examples\classic --preflight
```

Then, with the real token endpoint in the project's `.env` and `CSEVALS_LIVE=1`:

```powershell
.\.venv\Scripts\csevals record examples\classic --live --message "When are you open?"
.\.venv\Scripts\csevals run examples\classic --live
```
