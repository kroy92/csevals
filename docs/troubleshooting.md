# Troubleshooting

Every csevals command ends with an exit code (README.md) and prints what went wrong. Find the code, then the
message. Codes 2 to 5 are problems with the test or a service, never the agent's failure; 1 is the agent's failure.

## 2: a mistake in what was asked or in the files

| Message | What to do |
|---|---|
| `Unknown option: ...`, `... needs a value` | Check the command: `csevals` alone prints every command and option. |
| `<file>: unknown column 'tool_all' (did you mean 'tools_all'?)` and other `csevals check` lines | Fix that file and line, then run `csevals check <folder>` again. |
| `live runs need CSEVALS_LIVE=1, because they talk to a real agent and judge` | Set `$env:CSEVALS_LIVE = "1"` in this terminal, or the pipeline's variable. |
| `No case matches what was chosen with --agent, --case and --rubric.` | Check the names against the cases files (they are matched exactly). |
| `There is no recording for this case: ...` | A replay needs the case's recording: make it with `csevals record <folder> --live --case <id>`. |
| `These choices make N chats that write data, more than [limits] max_write_cases_per_run = M.` | Choose fewer cases or repeats, or raise the limit if the test data allows it. |

## 3: a sign-in or the preflight

| Message | What to do |
|---|---|
| `The environment variable NAME is not set.` | Add it to the project's `.env` (copy `.env.example`) or to the pipeline's variables. `csevals doctor` lists them all. |
| `sign-in: there is no saved sign-in for the agent's test user, or it has expired; run csevals signin` | Run `csevals signin <folder>` as the test user. In a pipeline (`user_cached`), run it on the agent machine as its service account. |
| `sign-in: that was another account than the test user` | Sign in again with the account in `[auth] user`. |
| `sign-in: the agent refused the sign-in (401)` or `(403)` | The test user or app can't use the agent: share the agent with it, check the app's API permission and admin consent, and that the agent is published. |
| `sign-in: AADSTS...` | Microsoft Entra ID's own message: the code (like AADSTS7000215, a wrong secret) says what to fix. |
| `Judge ...: sign-in: the judge's service refused the sign-in (400): ...Token tenant does not match resource tenant` | The Azure CLI signed in to another tenant: `az login --tenant <the judge's tenant>`, or set the judge's `tenant_id`. |
| `manual sign-in needs a person at the keyboard and no parallel workers` | Run it yourself in a terminal without `-n`, or answer the card with `sso` or `token_post`. |
| `sign-in: the SSO token exchange did not work: the agent answered 412: The bot is unable to exchange token...` (Agents SDK), or `...service: the service failed (502)` (Direct Line) | The agent could not swap the test user's token. Set its service provider to "Microsoft Entra ID V2 with client secrets" (not federated credentials), check that the Token exchange URL is the scope in `sso_scope`, then publish again ([sign-in.md](sign-in.md#sign-in-cards)). |
| `CONFIDENT_API_KEY is set, so DeepEval would upload results to Confident AI.` | Remove that variable before running csevals. |

## 4: csevals could not talk to the agent or the judge

| Message | What to do |
|---|---|
| `throttled: too many requests (429)` or `The agent hit a usage limit (...RateLimitReached).` | The environment's message limit was reached (developer and trial environments allow about 10 generative requests a minute). Lower `[limits] max_messages_per_minute` or `-n`, or wait and run again. |
| `timeout: the agent did not finish its reply in time` | Raise `[connection] turn_timeout_s`, or the step's `timeout_s` for a slow tool. |
| `not found: no agent answers at this address (404)` | Check the environment id and schema name, the connection string, or the token endpoint; publish the agent. |
| the same 404 with an app sign-in (`app_...`) while a signed-in user reaches the agent | The service doesn't let the app in. Check that the agent is set to No authentication, shared with the app and published, and that app-only (S2S) access is available in the environment. Where it isn't, Microsoft's answer is "App-only S2S access is not enabled for this environment" (405). |
| `service: the service failed (503)` | A problem on the service's side: run again later. |
| `connection: could not reach ...` | Check the network, a proxy, or the address in the settings. |
| `<metric>: <error>` with exit reason `judge error` | The judge failed: check its deployment name, its quota and `csevals check --preflight`. |

A message that may have reached the agent is never sent again, so a failed turn ends its case; the next run starts
afresh.

## 5: the judge's token budget

| Message | What to do |
|---|---|
| `project.toml [judge]: a live run needs max_tokens_per_run, the judge's token budget` | Set `max_tokens_per_run` in project.toml. |
| `The judge token budget is used up: N of M tokens for this worker.` | Raise `max_tokens_per_run`, or run fewer cases, repeats or metrics. With `-n`, each worker gets an equal share. |

## 1: a case did not pass

Read the case's line, then its timeline in `runs\<id>\share\traces\`. A judged score below 1.0 is marked "needs
review": read the judge's reason in `report.html`. Every question the judge was asked, and its whole answer, is in
the run's `private\judge_calls\<case>-1.json`, `-2.json`, ..., linked from the case in `report.html`. A case
whose repeats disagree is marked flaky. A known defect that suddenly passes is
reported too, so its case can be updated.

## Other things

- Windows prints `?` for some characters in a pipeline log: the reports keep them.
- `Warning: DeepEval is configured for read only environment. Test runs will not be written to disk.` at the
  start of a run is expected: csevals tells DeepEval not to write its own files (`settings.py`), because they
  would hold the chats unmasked.
- `csevals doctor <folder>` shows the versions, the sign-in and credential of every agent and judge, and which
  variables are set, without calling anything or showing any value.
