# Signing in

csevals talks to an agent the way the agent is set up in Copilot Studio (its harness, and Settings > Security >
Authentication). Find your agent's row, then read that section. Each one has the Copilot Studio settings, the
Microsoft Entra ID steps, the `agent.toml` settings, the `.env` names, and the least access each identity needs.

| The agent in Copilot Studio | How csevals talks to it (`[auth] method`) | Section |
|---|---|---|
| No authentication, "Require secured access" off | Direct Line, with the agent's token endpoint (`directline_token_endpoint`) | [direct-line.md](#direct-line-with-no-sign-in) |
| No authentication, "Require secured access" on | Direct Line, with a Direct Line secret (`directline_secret`) | [direct-line.md](#direct-line-with-no-sign-in) |
| Authenticate with Microsoft, or Authenticate manually with Microsoft Entra ID | The Agents SDK, as a signed-in test user (`user_device_code`, `user_browser`, `user_cached`) | [test-user.md](#a-signed-in-test-user-over-the-agents-sdk) |
| Authenticate manually, where the chat shows a sign-in card | Direct Line, answering the card (`[auth] sign_in` = `sso`, `token_post` or `manual`) | [sign-in-cards.md](#sign-in-cards) |
| Microsoft Copilot harness, No authentication, shared with an app | The Agents SDK, as that app (`app_secret`, `app_certificate`, `app_managed_identity`, `app_workload_identity`, `app_azure_pipelines`) | [app.md](#an-app-with-no-user-over-the-agents-sdk) |
| The judge, and the Dataverse reads of side-effect checks | azure-identity (`azure_cli`, `azure_pipelines`, `managed_identity`) or an API key | [judge-and-dataverse.md](#the-judge-and-dataverse) |

`csevals new <folder> --auth <method>` writes a project whose `agent.toml` is already set up for that method,
and an `.env.example` with every variable to fill in. Copy it to `.env`, fill in the values, and never commit it.

Three commands tell you whether a sign-in works, without opening a chat:

- `csevals doctor <folder>`: which sign-in and credential each agent would use, and which variables are set.
- `csevals signin <folder>`: only for a test user's sign-in, done once on each computer.
- `csevals check <folder> --preflight`: gets every token a live run needs. Exit code 3 means a sign-in problem.

csevals can't test: the Customer Conversation harness's own channels, Teams-only or Microsoft 365 Copilot-only
behaviour, voice, a Microsoft Copilot harness agent over Direct Line (it has no Native app channel), and a
username and password sign-in (blocked by multifactor authentication). See [../security.md](security.md) for the
risks of each method.

## Direct Line, with no sign-in

For a standard-harness agent set to **No authentication** (Settings > Security > Authentication). csevals talks to
it the way a website's chat does: through Direct Line 3.0, with a token for one chat. Nothing signs in as a user,
so the agent sees a new anonymous user in every chat. Examples: `examples\policy` and `examples\classic`.

### Which method

| Settings > Security > Web channel security | `[auth] method` | Where the token comes from |
|---|---|---|
| "Require secured access" off | `directline_token_endpoint` | The agent's token endpoint: Channels > Native app (it was called Mobile app) > Token Endpoint. |
| "Require secured access" on | `directline_secret` | Secret 1 or Secret 2 on the same page, which csevals exchanges for one chat's token. |

Turning "Require secured access" on or off can take up to two hours to work. Publish the agent before testing it:
Direct Line talks to the published version only.

If the Native app channel is not offered (it needs a premium licence in some tenants), the token endpoint can be
built from the environment id and the agent's schema name, as [sample-agents.md](sample-agents.md) explains for wave 1.

### agent.toml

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

### Least access, and keeping it safe

- A token endpoint needs no identity at all, but anyone who finds it can chat with the agent. Use it only for test
  agents without private data.
- A secret goes only into `.env` or a pipeline's secret variable. Copilot Studio gives two secrets that both
  work, so you can swap to the other one and then regenerate the first.

### Try it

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

## A signed-in test user, over the Agents SDK

For an agent set to **Authenticate with Microsoft**, or **Authenticate manually** with Microsoft Entra ID.
csevals chats through the Microsoft 365 Agents SDK as a test user, the way an app chats for a signed-in person.
Example: `examples\quiz`.

### Which method

| `[auth] method` | How the test user signs in the first time | Use it |
|---|---|---|
| `user_device_code` | A web page and a code, printed by `csevals signin` | On a laptop, or a remote machine without a browser |
| `user_browser` | A browser window | On a desktop |
| `user_cached` | Never: it uses only the sign-in saved by `csevals signin` | In a pipeline, on a self-hosted Windows agent |

The sign-in is saved encrypted for this Windows account (DPAPI) in `%LOCALAPPDATA%\csevals\sign-ins\`, one file per
project, agent and user, outside the project folder. A run never asks anyone to sign in: it uses the saved sign-in.
When that has expired, the preflight stops with exit code 3 and tells you to run `csevals signin` again.

### Microsoft Entra ID: one app registration (for the test client)

1. App registrations > New registration: single tenant, in the agent's tenant. Note the Application (client) ID
   and the Directory (tenant) ID.
2. API permissions > Add a permission > APIs my organization uses > **Power Platform API** > Delegated permissions >
   **CopilotStudio.Copilots.Invoke**. Grant admin consent if your tenant asks for it.
3. Authentication: for `user_browser`, add the platform **Mobile and desktop applications** with the redirect URI
   `http://localhost`; for `user_device_code` and `user_cached`, set **Allow public client flows** to Yes.
4. Make no client secret: this app is a public client.

### Copilot Studio

Publish the agent, and share it with the test user (or make the test user an owner). For the connection, copy either
the environment id and the agent's schema name (Settings > Advanced > Metadata), or Channels > App > the
**Connection string** under Microsoft 365 Agents SDK.

### agent.toml

```toml
[connection]
transport = "agents_sdk"
environment_id = "env:MY_AGENT_ENVIRONMENT_ID"
schema_name = "env:MY_AGENT_SCHEMA_NAME"

[auth]
method = "user_device_code"
tenant_id = "env:MY_AGENT_TENANT_ID"
client_id = "env:MY_AGENT_CLIENT_ID"   # the test client app from step 1
user = "env:MY_AGENT_TEST_USER"          # the test user's sign-in name
```

With the connection string instead, write `connection_url = "env:AGENT_CONNECTION_URL"` and leave out
`environment_id` and `schema_name`.

### Least access

- The test user: a test account that can use only the agents under test, with no admin roles, and its own
  test data. Several test users let cases that write data run apart.
- The test client app: only the delegated CopilotStudio.Copilots.Invoke permission. It can do nothing that the
  signed-in test user can't do.
- Only the test user's own sign-in is used: a sign-in by another account is refused and forgotten.

### Try it

```powershell
.\.venv\Scripts\csevals new my-user-agent --auth user_device_code
.\.venv\Scripts\csevals doctor examples\quiz
.\.venv\Scripts\csevals signin examples\quiz
.\.venv\Scripts\csevals check examples\quiz --preflight
```

Then, with `CSEVALS_LIVE=1`:

```powershell
.\.venv\Scripts\csevals run examples\quiz --live --case S1
```

## Sign-in cards

For an agent set to **Authenticate manually**, tested the way a website's chat meets it: the agent sends a sign-in
card, and someone has to answer it. csevals answers the card with a journey's `sign_in` step, in one of three ways
(`[auth] sign_in`). Over Direct Line, turn on "Require secured access" and use the Direct Line secret
([direct-line.md](#direct-line-with-no-sign-in)). The agent sends the same card over the Agents SDK too (see the last section).

| `[auth] sign_in` | How the card is answered | Unattended? |
|---|---|---|
| `sso` | The test user's token for the agent's Token exchange URL is sent to the agent (Microsoft Entra ID v2 with single sign-on) | Yes, after `csevals signin` once |
| `token_post` | A token from another OAuth provider, from a secret variable, is posted to the card's own secure address | Yes, if you can get that token |
| `manual` | A person opens the link, signs in and types the code | No: only with a person at the keyboard and no `-n` workers |

### Single sign-on (sso)

1. In Copilot Studio (Settings > Security > Authentication) choose **Authenticate manually** and the service
   provider **Microsoft Entra ID V2 with client secrets**. With "federated credentials" the agent refused every
   token exchange in our tests (it answers 412, "The bot is unable to exchange token"); with client secrets it
   worked over both transports.
2. The agent's own app registration (the one with that client secret) must expose an API with a scope, and that
   scope's address is the agent's **Token exchange URL**.
3. A second app registration, the test client: a public client (Allow public client flows: Yes) with the delegated
   permission to that scope, and admin consent. Add it to the scope's authorised client applications.
4. `csevals signin` saves the test user's sign-in for that scope. csevals sends the token only when the card asks
   for exactly `[auth] sso_scope`; any other card gets no token at all.

### agent.toml and the journey

```toml
[connection]
transport = "directline"
token_endpoint = "env:MY_AGENT_TOKEN_ENDPOINT"
region = "auto"

[auth]
method = "directline_secret"
secret = "env:MY_AGENT_DIRECTLINE_SECRET"
sign_in = "sso"
sso_tenant_id = "env:MY_AGENT_TENANT_ID"
sso_client_id = "env:MY_AGENT_TEST_CLIENT_ID"   # the test client app from step 3
sso_scope = "env:MY_AGENT_TOKEN_EXCHANGE_URL"
user = "env:MY_AGENT_TEST_USER"
```

`token_post` takes `sso_token = "env:..."` instead of the four `sso_` and `user` settings; `manual` takes nothing more.
A journey answers the card with a step whose value is the same as `[auth] sign_in`:

```toml
schema = 1

[[step]]
send = "Am I signed in?"

[[step]]
sign_in = "sso"
expect_text = "Signed in: yes"
```

### Over the Agents SDK

The chat itself is opened as the signed-in test user (`method = "user_device_code"`, [test-user.md](#a-signed-in-test-user-over-the-agents-sdk)),
and the agent still sends its sign-in card. `sso` and `manual` answer it the same way. `token_post` needs Direct
Line: after the token is posted, csevals reads the agent's answer without sending anything, and the Agents SDK
can't do that.

An SDK entry with `sso` needs two sign-ins of the same test user: one for the chat (the app in `[auth] client_id`)
and one for the Token exchange URL (the test client app in `sso_client_id`). `csevals signin` does both, so it may
show two device codes. Over the SDK a refused exchange comes back as the agent's own answer to the invoke, and
csevals reports its words: "sign-in: the SSO token exchange did not work: the agent answered 412: ...".

Over the SDK the chat is the test user's own account, and the agent remembers that account's sign-in, so its
card comes only in the first chat. Give the step `only_if_asked = true` and it does nothing when there is no
card (over Direct Line every chat is a new user, so the card always comes):

```toml
[[step]]
sign_in = "sso"
only_if_asked = true
```

### Least access

- The test client app has only the delegated permission to the agent's own scope.
- The token from `token_post` is a secret variable; the card's secure address is never saved.
- A validation code typed for `manual` is hidden from everything printed or saved.

## An app with no user, over the Agents SDK

For an agent built on the **Microsoft Copilot harness**, set to **No authentication** and shared with an app.
csevals chats through the Microsoft 365 Agents SDK as that app, with no user at all, so it runs unattended.
Standard-harness agents can't be reached this way: they take only a signed-in user ([test-user.md](#a-signed-in-test-user-over-the-agents-sdk)).

### Which method

| `[auth] method` | The app's credential | Use it |
|---|---|---|
| `app_certificate` | A certificate with its private key, in a PEM file | On a laptop or a self-hosted agent |
| `app_secret` | A client secret | Only for a short test: a secret works from anywhere until it expires |
| `app_managed_identity` | The Azure machine's own identity | On an Azure VM or a self-hosted agent in Azure |
| `app_workload_identity` | A federated token file | In Kubernetes and other workload-identity hosts |
| `app_azure_pipelines` | The pipeline's service connection (workload identity federation) | In Azure Pipelines, with no stored secret |

### Microsoft Entra ID: one app registration

1. App registrations > New registration: single tenant, in the agent's tenant. Note the client ID and tenant ID.
2. API permissions > Add a permission > APIs my organization uses > **Power Platform API** > **Application
   permissions** > **CopilotStudio.Copilots.Invoke**. Grant admin consent.
3. Certificates & secrets: upload the certificate's public part (keep the private key yourself), or for
   `app_azure_pipelines` add a federated credential for the pipeline's service connection.

### Copilot Studio

1. In the agent's **Share** pane, add the app. Save, then open the pane again to see that it is there.
2. Set the agent to **No authentication**, then save and publish it.
3. Channels > App: copy the **Connection string** under Microsoft 365 Agents SDK.
4. Check the agent's other channels: sharing it with the app doesn't protect a channel that anyone can open.

### agent.toml

```toml
[connection]
transport = "agents_sdk"
connection_url = "env:MY_AGENT_CONNECTION_URL"

[auth]
method = "app_certificate"
tenant_id = "env:MY_AGENT_TENANT_ID"
client_id = "env:MY_AGENT_APP_CLIENT_ID"
certificate = "env:MY_AGENT_CERTIFICATE_PATH"   # the PEM file's path, outside the repository
```

`app_secret` takes `secret = "env:..."` instead of `certificate`; `app_azure_pipelines` takes
`service_connection_id = "env:..."`; `app_managed_identity` needs no settings (add `client_id` for a
user-assigned identity).

### Least access

- The app has only the application permission CopilotStudio.Copilots.Invoke, and only the agents shared with it.
- Keep a separate app registration for tests, apart from any production app.
- Its tools must use a shared connection: an app can't sign in to a tool as a user.

### Try it

```powershell
.\.venv\Scripts\csevals new my-app-agent --auth app_certificate
.\.venv\Scripts\csevals doctor my-app-agent
```

## The judge and Dataverse

Besides the agent, a live run signs in to two more services: the judge's model (project.toml `[judges.<name>]`)
and, for side-effect checks, Dataverse (the agent's `side_effects.toml`). Both use azure-identity.

| `auth` | Who signs in | Use it |
|---|---|---|
| `azure_cli` (the default) | The account of `az login` on this computer | On a laptop |
| `azure_pipelines` | The pipeline's service connection, with `tenant_id`, `client_id` and `service_connection_id` | In Azure Pipelines, with no stored secret |
| `managed_identity` | The Azure machine's own identity (`client_id` for a user-assigned one) | On an Azure VM or self-hosted agent in Azure |
| `api_key` (judges only) | A key from a secret variable: `api_key = "env:..."` | Only where Microsoft Entra ID can't be used |

For `azure_cli` in a tenant without an Azure subscription (like a Copilot Studio developer tenant), sign in with
`az login --tenant <tenant id> --allow-no-subscriptions`, and give the judge or `side_effects.toml` that
`tenant_id`, so the right account is used when you have several.

### Least access

- The judge's identity: the **Cognitive Services User** role on the Foundry resource (it covers OpenAI and Claude
  models; Cognitive Services OpenAI User covers OpenAI models only). Owner and Contributor don't allow model calls.
- The Dataverse identity: read access to the tables the checks read, and nothing else. For an app or pipeline
  identity, add it as an application user in the environment, with a security role that only reads those tables.
  csevals only ever reads (GET) from Dataverse.
- A judge's API key is hidden from everything printed or saved, like every secret.

### Try it

`csevals doctor` names the credential each one would use; `csevals check --preflight` gets their tokens and asks
the judge's service for its list of models, which uses no tokens of the budget.

```powershell
.\.venv\Scripts\csevals doctor examples\policy
.\.venv\Scripts\csevals check examples\policy --preflight
```
