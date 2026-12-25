# The judge's and Dataverse's sign-in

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

## Least access

- The judge's identity: the **Cognitive Services User** role on the Foundry resource (it covers OpenAI and Claude
  models; Cognitive Services OpenAI User covers OpenAI models only). Owner and Contributor don't allow model calls.
- The Dataverse identity: read access to the tables the checks read, and nothing else. For an app or pipeline
  identity, add it as an application user in the environment, with a security role that only reads those tables.
  csevals only ever reads (GET) from Dataverse.
- A judge's API key is hidden from everything printed or saved, like every secret.

## Try it

`csevals doctor` names the credential each one would use; `csevals check --preflight` gets their tokens and asks
the judge's service for its list of models, which uses no tokens of the budget.

```powershell
.\.venv\Scripts\csevals doctor examples\policy
.\.venv\Scripts\csevals check examples\policy --preflight
```
