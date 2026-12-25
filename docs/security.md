# Security notes

What csevals keeps safe, how each sign-in method can go wrong, and how both are tested.
The tests for this page run with:

```powershell
.\.venv\Scripts\csevals selftest -k "test_faults or test_secret_scan"
```

## What csevals never does

| Rule | How |
|---|---|
| No IDs or secrets in project files | `csevals check` refuses an agent ID, user, secret, certificate or token endpoint written in a file: they must be `env:NAME`. The values come from the project's `.env` (git-ignored) or the pipeline's variables. |
| Nothing secret printed or saved | Everything printed or saved goes through masking: a GUID becomes `<id-1>`, a sign-in token `<token>`, an e-mail address `<email>`. Secrets read with `env:` become `<secret>`, the test users' names (`[privacy] mask_names_from`) `<test user>`, Direct Line conversation ids `<conversation>`, typed validation codes `<validation code>`. The keys `aadObjectId` (a user's Entra ID) and `sasUrl` (where anyone could post a token for the user) are dropped. |
| No chat text in shared reports | `runs\<id>\share\` has only the checks, scores and reasons unless `[privacy] share_chat_text = true`. The whole chats (masked) and the judge's saved calls are in `runs\<id>\private\`, which is deleted after `[privacy] keep_private_days`. |
| No unmasked copies by DeepEval | DeepEval runs in its read-only mode, so it saves no copy of the chats it scores; its telemetry, tracing and `.env` reading are off. A run stops at the preflight if `CONFIDENT_API_KEY` is set, because DeepEval would upload the results. |
| No live call by mistake | A live run or recording needs both `--live` and `CSEVALS_LIVE=1`. Plain `pytest` and `csevals selftest` never call anything. |
| No change made twice | Only safe calls are tried again: opening a chat over the Agents SDK, and Direct Line reads (waiting as long as `Retry-After` asks). A message that may have reached the agent is never sent again. |
| No writes outside the agent's own | Side-effect checks only read Dataverse (GET). Cases that write data are capped by `[limits] max_write_cases_per_run`. |

## Threat notes per sign-in method

| `[auth] method` | What csevals holds | What could go wrong | What limits it |
|---|---|---|---|
| `user_device_code`, `user_browser` | The test user's saved sign-in (MSAL refresh token), encrypted for this Windows account (DPAPI), in `%LOCALAPPDATA%\csevals\sign-ins\`, outside the project | Anyone running as this Windows account can use the test user's access. A device code sent to you by someone else signs you in for them. | A test user with access to the test agent only. Start device codes only yourself (`csevals signin`). A sign-in by another account is refused and forgotten. |
| `user_cached` | The same saved sign-in, on a pipeline's self-hosted Windows agent | The agent machine's service account can use it. It expires when unused. | A dedicated agent pool. The preflight stops with exit code 3 and "run csevals signin" when it has expired; nothing asks for a sign-in unattended. |
| `app_secret` | A client secret in a secret variable | A leaked secret works from anywhere until it expires. | Short expiry; the app has only the agent's API permission; the secret is `<secret>` in all output. Prefer one of the methods below. |
| `app_certificate` | A PEM file with the private key | Whoever can read the file can sign in as the app. | Keep it outside the repository, readable only by the run's account. |
| `app_managed_identity`, `app_workload_identity`, `app_azure_pipelines` | No stored secret | Anyone who can run a pipeline with that service connection or identity. | Limit the service connection to the pipelines that need it, with the fewest roles. |
| `directline_token_endpoint` | Nothing secret: the token endpoint of an agent with secured access off | Anyone who finds the address can chat with the agent. | Use it only for test agents without private data. It is still `env:` and never printed. |
| `directline_secret` | The Direct Line secret in a secret variable, exchanged for one chat's token | The secret lets anyone chat with the agent as any user id. | A secret variable; `<secret>` in all output; rotate it (the channel has two secrets). |
| `sign_in = "sso"` | The test user's token for the agent's Token exchange URL, from the saved sign-in | A token sent to the wrong place. | It is sent only when the sign-in card asks for exactly `[auth] sso_scope`; otherwise no token is sent at all. The agent's own client secret (its "with client secrets" provider) lives only in Copilot Studio; csevals never holds it. |
| `sign_in = "token_post"` | A provider's token in a secret variable | Posted to the wrong card. | It goes only to the card's own `sasUrl`, which is never saved. |
| `sign_in = "manual"` | Nothing: a person signs in and types the code | Not repeatable, and needs a person. | Refused at the preflight when nobody is at the keyboard or with parallel workers (exit code 3). |

Judges and Dataverse sign in with azure-identity (`azure_cli` on a laptop, a pipeline identity in CI) or a judge's
API key from a secret variable, which is hidden like every secret. Give the judge's identity only the role to call
its model, and Dataverse's identity only read access to the tables the side-effect checks read.

`csevals builtin-eval` signs a maker in (a saved sign-in, like `user_device_code`) with an app that has only the
delegated `CopilotStudio.MakerOperations` permissions, and reads the test cases' questions from Dataverse (GET
only). It needs `--live` and `CSEVALS_LIVE=1`, like every command that reaches a real agent.

## How it is tested

| Test | What it proves |
|---|---|
| `tests\test_faults.py` | Over the Agents SDK: a refused sign-in gives 3; an expired saved sign-in stops the run before any chat (3); a chat that can't be opened is tried three times (waiting 5 then 15 seconds), then gives 4; a failed (503) or throttled (429) turn gives 4 and is never sent again; a turn longer than `turn_timeout_s` gives 4; a usage-limit reply is an error (4), not the agent's failure. |
| `tests\test_faults_directline.py` | Over Direct Line: reads tried again after 429 (as `Retry-After` asks) or a lost network, then 4; a refused message is never posted again (4); a token refused in the middle of a chat gives 3; an agent that never answers gives 4. |
| `tests\test_faults_judge.py` | A judge that can't be reached gives 4; a token budget that runs out stops the judge and gives 5. |
| `tests\test_secret_scan.py` | After a live run with made-up secrets in the agent's replies, the variables and the judge's reason, no file it wrote (shared, private, history) and nothing it printed shows any of them. |
