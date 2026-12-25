# Signing in: which page to read

csevals talks to an agent the way the agent is set up in Copilot Studio (its harness, and Settings > Security >
Authentication). Find your agent's row, then read that page. Each page has the Copilot Studio settings, the
Microsoft Entra ID steps, the `agent.toml` settings, the `.env` names, and the least access each identity needs.

| The agent in Copilot Studio | How csevals talks to it (`[auth] method`) | Page |
|---|---|---|
| No authentication, "Require secured access" off | Direct Line, with the agent's token endpoint (`directline_token_endpoint`) | [direct-line.md](direct-line.md) |
| No authentication, "Require secured access" on | Direct Line, with a Direct Line secret (`directline_secret`) | [direct-line.md](direct-line.md) |
| Authenticate with Microsoft, or Authenticate manually with Microsoft Entra ID | The Agents SDK, as a signed-in test user (`user_device_code`, `user_browser`, `user_cached`) | [test-user.md](test-user.md) |
| Authenticate manually, where the chat shows a sign-in card | Direct Line, answering the card (`[auth] sign_in` = `sso`, `token_post` or `manual`) | [sign-in-cards.md](sign-in-cards.md) |
| Microsoft Copilot harness, No authentication, shared with an app | The Agents SDK, as that app (`app_secret`, `app_certificate`, `app_managed_identity`, `app_workload_identity`, `app_azure_pipelines`) | [app.md](app.md) |
| The judge, and the Dataverse reads of side-effect checks | azure-identity (`azure_cli`, `azure_pipelines`, `managed_identity`) or an API key | [judge-and-dataverse.md](judge-and-dataverse.md) |

`csevals new <folder> --auth <method>` writes a project whose `agent.toml` is already set up for that method,
and an `.env.example` with every variable to fill in. Copy it to `.env`, fill in the values, and never commit it.

Three commands tell you whether a sign-in works, without opening a chat:

- `csevals doctor <folder>`: which sign-in and credential each agent would use, and which variables are set.
- `csevals signin <folder>`: only for a test user's sign-in, done once on each computer.
- `csevals check <folder> --preflight`: gets every token a live run needs. Exit code 3 means a sign-in problem.

csevals can't test: the Customer Conversation harness's own channels, Teams-only or Microsoft 365 Copilot-only
behaviour, voice, a Microsoft Copilot harness agent over Direct Line (it has no Native app channel), and a
username and password sign-in (blocked by multifactor authentication). See [../security.md](../security.md) for the
risks of each method.
