# Microsoft Copilot harness agents, signed in as an app

For an agent built on the **Microsoft Copilot harness**, set to **No authentication** and shared with an app.
csevals chats through the Microsoft 365 Agents SDK as that app, with no user at all, so it runs unattended.
Standard-harness agents can't be reached this way: they take only a signed-in user ([test-user.md](test-user.md)).

## Which method

| `[auth] method` | The app's credential | Use it |
|---|---|---|
| `app_certificate` | A certificate with its private key, in a PEM file | On a laptop or a self-hosted agent |
| `app_secret` | A client secret | Only for a short test: a secret works from anywhere until it expires |
| `app_managed_identity` | The Azure machine's own identity | On an Azure VM or a self-hosted agent in Azure |
| `app_workload_identity` | A federated token file | In Kubernetes and other workload-identity hosts |
| `app_azure_pipelines` | The pipeline's service connection (workload identity federation) | In Azure Pipelines, with no stored secret |

## Microsoft Entra ID: one app registration

1. App registrations > New registration: single tenant, in the agent's tenant. Note the client ID and tenant ID.
2. API permissions > Add a permission > APIs my organization uses > **Power Platform API** > **Application
   permissions** > **CopilotStudio.Copilots.Invoke**. Grant admin consent.
3. Certificates & secrets: upload the certificate's public part (keep the private key yourself), or for
   `app_azure_pipelines` add a federated credential for the pipeline's service connection.

## Copilot Studio

1. In the agent's **Share** pane, add the app. Save, then open the pane again to see that it is there.
2. Set the agent to **No authentication**, then save and publish it.
3. Channels > App: copy the **Connection string** under Microsoft 365 Agents SDK.
4. Check the agent's other channels: sharing it with the app doesn't protect a channel that anyone can open.

## agent.toml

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

## Least access

- The app has only the application permission CopilotStudio.Copilots.Invoke, and only the agents shared with it.
- Keep a separate app registration for tests, apart from any production app.
- Its tools must use a shared connection: an app can't sign in to a tool as a user.

## Try it

```powershell
.\.venv\Scripts\csevals new my-app-agent --auth app_certificate
.\.venv\Scripts\csevals doctor my-app-agent
```
