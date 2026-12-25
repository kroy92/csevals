# Agents that need a signed-in user, over the Agents SDK

For an agent set to **Authenticate with Microsoft**, or **Authenticate manually** with Microsoft Entra ID.
csevals chats through the Microsoft 365 Agents SDK as a test user, the way an app chats for a signed-in person.
Example: `examples\quiz`.

## Which method

| `[auth] method` | How the test user signs in the first time | Use it |
|---|---|---|
| `user_device_code` | A web page and a code, printed by `csevals signin` | On a laptop, or a remote machine without a browser |
| `user_browser` | A browser window | On a desktop |
| `user_cached` | Never: it uses only the sign-in saved by `csevals signin` | In a pipeline, on a self-hosted Windows agent |

The sign-in is saved encrypted for this Windows account (DPAPI) in `%LOCALAPPDATA%\csevals\sign-ins\`, one file per
project, agent and user, outside the project folder. A run never asks anyone to sign in: it uses the saved sign-in.
When that has expired, the preflight stops with exit code 3 and tells you to run `csevals signin` again.

## Microsoft Entra ID: one app registration (for the test client)

1. App registrations > New registration: single tenant, in the agent's tenant. Note the Application (client) ID
   and the Directory (tenant) ID.
2. API permissions > Add a permission > APIs my organization uses > **Power Platform API** > Delegated permissions >
   **CopilotStudio.Copilots.Invoke**. Grant admin consent if your tenant asks for it.
3. Authentication: for `user_browser`, add the platform **Mobile and desktop applications** with the redirect URI
   `http://localhost`; for `user_device_code` and `user_cached`, set **Allow public client flows** to Yes.
4. Make no client secret: this app is a public client.

## Copilot Studio

Publish the agent, and share it with the test user (or make the test user an owner). For the connection, copy either
the environment id and the agent's schema name (Settings > Advanced > Metadata), or Channels > App > the
**Connection string** under Microsoft 365 Agents SDK.

## agent.toml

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

## Least access

- The test user: a test account that can use only the agents under test, with no admin roles, and its own
  test data. Several test users let cases that write data run apart.
- The test client app: only the delegated CopilotStudio.Copilots.Invoke permission. It can do nothing that the
  signed-in test user can't do.
- Only the test user's own sign-in is used: a sign-in by another account is refused and forgotten.

## Try it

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
