# Test agents: what you set up by hand

Phase D of [PLAN.md](../PLAN.md) proves csevals on five small sample agents. This page lists the steps that
only a person can do: creating each empty agent in Copilot Studio, its settings, the app registrations in
Microsoft Entra ID, publishing, and copying values into a `.env` file. What each agent does, and what it
proves, is in [sample-agents.md](sample-agents.md).

Work one agent at a time, in this order. Each one ends with a live run.

| Wave | Agent | Kind | How csevals talks to it |
|---|---|---|---|
| 1 | CSE-Policy | standard harness, generative, no sign-in | Direct Line, token endpoint |
| 2 | CSE-Classic | standard harness, classic topics, no sign-in | Direct Line, token endpoint (and secret, from wave 3) |
| 3 | CSE-Orders | standard harness, generative, tools, Authenticate with Microsoft | Agents SDK as a user |
| 4 | CSE-Secure | standard harness, classic, sign-in with SSO | Direct Line + SSO, and Agents SDK as a user |
| 5 | CSE-Copilot | Microsoft Copilot harness, no sign-in | Agents SDK as an app, and as a user |

Who does what in each wave:

1. You create the empty agent and do its "Create" steps below, then tell me its name.
2. I clone it into `%USERPROFILE%\csevals-sample-agents\<agent>\` (outside this repo, because the
   cloned files hold IDs), build its topics with the Copilot Studio Author agent, check them and push them.
3. You do its "After my push" steps: publish, channel settings, and the values for `.env`.
4. I write its csevals project in `examples\<name>\`, after recording a first chat with `csevals record`, to see
   what the agent really sends.
5. You run it (see "Run a wave" at the end), and I fix what the run shows.

## Before you start (once)

1. Use the quiz agent's environment for every sample agent. Generative answers there are limited to about
   10 requests a minute, so the projects keep `max_messages_per_minute` low.
2. Make one solution for all the sample agents, so they are easy to find and remove later:
   Copilot Studio > **…** (bottom of the side bar) > **Solutions** > **New solution**.
   - Display name `CSE sample agents`, name `csesampleagents`.
   - Publisher: **New publisher**, display name `csevals`, name `csevals`, prefix `cse`.
   - Your preferred solution stays as it is. So for each agent, on its create page select **…** >
     **Edit advanced settings** and pick `CSE sample agents` before you select **Create**.
   - After you make a flow (waves 2 and 3), check it is listed in `CSE sample agents`; if it isn't, add it
     there with **Add existing**.
3. Agents 1 to 4 use the standard harness, which is made in the classic experience:
   Copilot Studio Home > **…** (bottom of the side bar) > **Open classic experience**.
4. Never paste a secret, token, URL with a token, or ID into the chat. Each value goes into the example's own
   file, `examples\<name>\.env`, as one line `NAME=value`. csevals reads it; I never open it.
5. Every project also needs `JUDGE_FOUNDRY_URL` in its `.env` (the same value as in `examples\quiz\.env`).

## Wave 1: CSE-Policy (knowledge answers with citations)

Create:

1. Classic experience > **Agents** > under **Start with an agent template**, select **Website Q&A**.
2. Name: `CSE-Policy`.
3. Replace the default knowledge source with `https://www.gov.uk/accepting-returns-and-giving-refunds`.
4. Select **Create**.
5. **Settings** > **Generative AI**: "Use generative AI orchestration for your agent's responses?" is **Yes**.
6. **Settings** > **Security** > **Authentication**: **No authentication**. Save.
7. **Settings** > **Security** > **Web channel security**: **Require secured access** is off.
8. **Settings**: **Let other agents connect to and use this one** is on (CSE-Orders uses this agent in wave 3).
9. **Settings** > **Generative AI**: **Allow ungrounded responses** off and **Use information from the web**
   off, so it answers only from the gov.uk page (the template turns the first on; my push sets both).

After my push:

1. **Publish**.
2. **Channels** > **Native app** (it used to be called Mobile app) > **Token Endpoint** > **Copy**.
   In some tenants this channel is premium and shows only an **Extend trial** offer. Close the offer (accepting
   it accepts licence terms for the tenant) and write the address from its fixed pattern instead, with the
   environment ID and the agent's schema name from **Settings** > **Advanced** > **Metadata**:
   `https://<environment ID without dashes, with a dot before its last two characters>.environment.api.powerplatform.com/powervirtualagents/botsbyschema/<schema name>/directline/token?api-version=2022-03-01-preview`.
   Microsoft's guidance is to copy the address, so build it only when copying isn't offered;
   `csevals check examples\policy --preflight` shows whether it gives a token. (That is how CSE-Policy got its
   address on 2026-12-24.)
3. In `examples\policy\.env`: `POLICY_TOKEN_ENDPOINT=` and the address, plus `JUDGE_FOUNDRY_URL`. The file must be
   named exactly `.env` (not `.env.txt`) and saved as UTF-8 without a byte-order mark; the one-line PowerShell
   command below writes it that way, asking for the address so it never appears anywhere else:

```powershell
$e = Read-Host "Paste the token endpoint"; $j = (Select-String -Path "$PWD\examples\quiz\.env" -Pattern "^JUDGE_FOUNDRY_URL=").Line; [System.IO.File]::WriteAllText("$PWD\examples\policy\.env", "POLICY_TOKEN_ENDPOINT=$e`n$j`n")
```

## Wave 2: CSE-Classic (built-in topics, cards, handoff, a slow tool)

Create:

1. Classic experience > **Agents** > **New agent**. Skip the description and use the **Configure** tab.
   Name: `CSE-Classic`. **…** > **Edit advanced settings**: solution `CSE sample agents`. Select **Create**.
2. **Settings** > **Generative AI**: orchestration **No** (classic: topics are picked by their trigger phrases).
3. **Settings** > **Security** > **Authentication**: **No authentication**. **Web channel security**:
   **Require secured access** off.
4. The slow tool: **Tools** > **Add a tool** > **Agent flow** (under **Create new**). Between the trigger and
   **Respond to the agent**, add the **Delay** action: count `20`, unit `Second`. In **Respond to the agent**,
   add a text output `result` with the value `Slow job finished`. Name the flow `CSE Slow job`, then
   **Publish**. It must answer in real time: in **Respond to the agent** > **Settings** > **Networking**,
   **Asynchronous response** is off.

If the new agent's Settings or Tools pages never finish loading (this happened for CSE-Classic on 2026-12-24),
steps 2 and 3 can go into the YAML build instead (authentication, orchestration), and the flow can be created
through the Dataverse Web API in the solution, with the same trigger and response as the environment's other
agent flows. That is how CSE-Classic was built; PLAN.md step D2 has the details.

After my push: **Publish**; **Channels** > **Native app** > **Token Endpoint** > **Copy** (if it offers only a
trial, write the address as in wave 1); in `examples\classic\.env`: `CLASSIC_TOKEN_ENDPOINT=` and the value,
plus `JUDGE_FOUNDRY_URL` (wave 1's command works with `classic` and `CLASSIC_TOKEN_ENDPOINT` in place of
`policy` and `POLICY_TOKEN_ENDPOINT`).

## Wave 3: CSE-Orders (tools, a Dataverse table, child and connected agents)

CSE-Policy must be published first, with **Let other agents connect to and use this one** on.

CSE-Orders keeps the new agent's own sign-in, **Authenticate with Microsoft**, and csevals talks to it through
the Agents SDK as the test user. Direct Line sends no planner events (seen with CSE-Policy), and only those show
which tools the agent used, with which arguments and how they ended. Built on 2026-12-24 like this:

1. The agent, in the portal as the environment's admin account (the built-in browser pane of this app works; the Edge window
   of the automation tools signs in as another account): **Agents** > the arrow next to **New agent** >
   **Agent (Standard)** > name `CSE-Orders` > **Agent settings**: solution `CSE sample agents`, schema name
   `orders` > **Create**. Leave its sign-in and generative orchestration as they are.
2. The rest without the portal (I do these): the Ticket table `cse_ticket` (Title, Order number, Category,
   Priority, Details) through the Dataverse Web API; the agent flows `CSE Get order status` and
   `CSE Create ticket` and the cloud flow `CSE Ticket priority`, in the solution, with a connection reference
   `CSE Dataverse` bound to the environment's existing Dataverse connection, so no new connection or consent is
   needed; the instructions, the two tools, the Returns specialist child agent and CSE-Policy as a connected
   agent in the clone's YAML; then push and publish.
3. You: sign the test user in once with `csevals signin examples\orders` (a device code).

`examples\orders\.env` needs `ORDERS_ENVIRONMENT_ID`, `ORDERS_SCHEMA_NAME` (`cse_orders`), `ORDERS_TENANT_ID`,
`ORDERS_CLIENT_ID`, `ORDERS_TEST_USER`, `DATAVERSE_URL` and `JUDGE_FOUNDRY_URL`: the same environment, tenant,
test client app and test user as the quiz, so this command writes it from the quiz's `.env` without showing a
value:

```powershell
$q = Get-Content "$PWD\examples\quiz\.env"; function v($n) { (($q | Select-String -Pattern "^$n=").Line -split "=", 2)[1] }; [System.IO.File]::WriteAllText("$PWD\examples\orders\.env", "ORDERS_ENVIRONMENT_ID=$(v 'COPILOTSTUDIOAGENT__ENVIRONMENTID')`nORDERS_SCHEMA_NAME=cse_orders`nORDERS_TENANT_ID=$(v 'COPILOTSTUDIOAGENT__TENANTID')`nORDERS_CLIENT_ID=$(v 'COPILOTSTUDIOAGENT__AGENTAPPID')`nORDERS_TEST_USER=$(v 'QUIZ_TEST_USER')`nDATAVERSE_URL=$(v 'DATAVERSE_URL')`nJUDGE_FOUNDRY_URL=$(v 'JUDGE_FOUNDRY_URL')`n")
```

The Direct Line secret, first planned for CSE-Orders, is shown with CSE-Classic (`classic_secret` in
`examples\classic`): in CSE-Classic, **Settings** > **Security** > **Web channel security** > **Secret 1** >
**Copy** (in your own browser: the app's browser pane can't write to the clipboard), then run this and paste:

```powershell
$s = Read-Host "Paste CSE-Classic's Secret 1"; [System.IO.File]::AppendAllText("$PWD\examples\classic\.env", "`nCLASSIC_DIRECTLINE_SECRET=$s`n")
```

## Wave 4: CSE-Secure (sign-in with SSO)

Two app registrations in Microsoft Entra ID (Azure portal > **App registrations** > **New registration**, both
**Single tenant**, in the agent's tenant):

A. `CSE-Secure auth` (the agent signs users in with it):

1. **Authentication** > **Add a platform** > **Web**, redirect URI
   `https://token.botframework.com/.auth/web/redirect`. Tick **Access tokens** and **ID tokens**.
2. **API permissions** > **Add a permission** > **Microsoft Graph** > **Delegated**: `openid`, `profile`.
   Then **Grant admin consent**.
3. **Expose an API** > **Add a scope** (accept the suggested Application ID URI): scope name `csevals.sso`,
   **Admins and users**, display name `csevals.sso`, description `Allows the app to sign the user in.`,
   **Enabled**. Copy the full scope, like `api://<client id>/csevals.sso`.

B. `CSE-Secure test client` (csevals signs the test user in with it):

1. **Authentication** > **Add a platform** > **Mobile and desktop applications**, redirect URI
   `http://localhost`. Under **Advanced settings**, **Allow public client flows**: **Yes**.
2. **API permissions** > **Add a permission** > **My APIs** > `CSE-Secure auth` > `csevals.sso`. Then
   **Grant admin consent**.

C. Back in `CSE-Secure auth` > **Expose an API** > **Add a client application**: the test client's
   **Application (client) ID**, tick the `csevals.sso` scope, **Add application**.

Create the agent:

1. Classic experience > **Agents** > **New agent** > **Configure** tab. Name: `CSE-Secure`. **…** > **Edit
   advanced settings**: solution `CSE sample agents`. **Create**.
2. **Settings** > **Generative AI**: orchestration **No**.
3. `CSE-Secure auth` > **Certificates & secrets** > **New client secret**, and copy its **Value**.
4. **Settings** > **Security** > **Authentication** > **Authenticate manually**, **Require users to sign in** on,
   service provider **Microsoft Entra ID V2 with client secrets**: client ID of `CSE-Secure auth`, the client
   secret from step 3, **Token exchange URL** = the full scope from A3, scopes `profile openid`. **Save**.
   (With "federated credentials" the agent refused every token exchange: 412, "The bot is unable to exchange
   token".)
5. **Settings** > **Security** > **Web channel security**: the example uses the token endpoint, so leave
   **Require secured access** off for it. For a real agent turn it on and use the Direct Line secret
   ([sign-in/sign-in-cards.md](sign-in/sign-in-cards.md)).
6. **Share** the agent with the test user (the quiz's test user), for the Agents SDK entry.

After my push: **Publish**. Then in `examples\secure\.env`:

| Name | Value |
|---|---|
| `SECURE_TOKEN_ENDPOINT` | **Channels** > **Mobile app** (or **Native app**): the token endpoint |
| `SECURE_TENANT_ID` | the tenant ID (same as `COPILOTSTUDIOAGENT__TENANTID`) |
| `SECURE_SSO_CLIENT_ID` | the client ID of `CSE-Secure test client` |
| `SECURE_SSO_SCOPE` | the full scope from A3 (the Token exchange URL) |
| `SECURE_TEST_USER` | the test user (same as `QUIZ_TEST_USER`) |
| `SECURE_ENVIRONMENT_ID` | **Settings** > **Advanced** > **Metadata**: Environment ID |
| `SECURE_SCHEMA_NAME` | **Settings** > **Advanced** > **Metadata**: Schema name |
| `SECURE_CLIENT_ID` | the quiz's app (same as `COPILOTSTUDIOAGENT__AGENTAPPID`) |
| `JUDGE_FOUNDRY_URL` | as in the quiz |

Then sign the test user in once: `csevals signin examples\secure`. The `secure_sdk` entry asks twice: once
for the chat and once for the Token exchange URL.

## Wave 5: CSE-Copilot (Microsoft Copilot harness, app-only and signed in)

This harness bills Copilot Credits, so check the environment has capacity first. It also needs app-only
access (service-to-service) to be available in the tenant, and no data policy that blocks "Chat without
Microsoft Entra ID authentication".

A certificate for the app (Git for Windows has `openssl`). Keep the files outside the repo:

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.csevals" | Out-Null
& "C:\Program Files\Git\usr\bin\openssl.exe" req -x509 -newkey rsa:2048 -nodes -days 180 -subj "/CN=csevals-copilot" -keyout "$env:USERPROFILE\.csevals\copilot-key.pem" -out "$env:USERPROFILE\.csevals\copilot-cert.pem"
Get-Content "$env:USERPROFILE\.csevals\copilot-cert.pem", "$env:USERPROFILE\.csevals\copilot-key.pem" | Set-Content "$env:USERPROFILE\.csevals\copilot-app.pem"
```

The app registration `CSE-Copilot caller` (**Single tenant**):

1. **Certificates & secrets** > **Certificates** > **Upload certificate**: `copilot-cert.pem`.
2. **API permissions** > **Add a permission** > **APIs my organization uses** > **Power Platform API** >
   **Application permissions** > `CopilotStudio.Copilots.Invoke`. Then **Grant admin consent**.

Create the agent (in the normal, new designer, not the classic experience):

1. Copilot Studio Home > **Agent** tile. Name: `CSE-Copilot`. In **Agent settings**, solution
   `CSE sample agents`. Paste the instructions from [sample-agents.md](sample-agents.md). **Save**.
2. Add the knowledge site and the workflow tool listed in [sample-agents.md](sample-agents.md).
3. Authentication: **No authentication**. **Save**.
4. **Share**: add `CSE-Copilot caller` and the test user. Save, then reopen the pane to check both are there.
5. **Publish**.
6. **Triggers** > **Microsoft 365 Agents SDK** shows the environment ID and the agent's schema name.

In `examples\copilot\.env`: `COPILOT_ENVIRONMENT_ID`, `COPILOT_SCHEMA_NAME`, `COPILOT_TENANT_ID`,
`COPILOT_APP_CLIENT_ID` (the caller app), `COPILOT_APP_CERTIFICATE` (the full path of `copilot-app.pem`),
`COPILOT_CLIENT_ID` (the quiz's app, for the signed-in entry), `COPILOT_TEST_USER`, and `JUDGE_FOUNDRY_URL`.
Then `csevals signin examples\copilot` for the signed-in entry.

What the live runs showed (25 December 2026): the agent, set to No authentication, takes a signed-in user,
and `copilot_user` passed 3 of 3. App-only did not work in this environment: the app's token was right, but
the service answered "App-only S2S access is not enabled for this environment" (405). Microsoft says app-only
access needs an environment where it is available, so `copilot_app`'s case is switched off until it is.

## Run a wave

In your own terminal, from this folder, with `<name>` the example's folder name:

```powershell
.\.venv\Scripts\csevals doctor examples\<name>
.\.venv\Scripts\csevals check examples\<name> --preflight
$env:CSEVALS_LIVE = "1"
.\.venv\Scripts\csevals run examples\<name> --live
```

`doctor` shows each agent's transport and sign-in and says only "set" or "not set" for each value.

## Removing the sample agents later

Deleting a solution doesn't delete what is in it. Delete each agent (**Agents** > **…** > **Delete**), the
three flows, the `Ticket` table, the three app registrations, and `%USERPROFILE%\.csevals\copilot-*.pem`.
