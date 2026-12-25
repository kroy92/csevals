"""Sign in as an app, with no user, for agents that allow it: for example a Microsoft Copilot harness agent
set to "No authentication" and shared with an app registration (PLAN.md section 4.3).

The agent.toml [auth] methods, and the azure-identity credential each one uses (credentials.py):
- app_secret: ClientSecretCredential, with secret = "env:NAME";
- app_certificate: CertificateCredential, with certificate = "env:NAME" (a PEM file with the private key);
- app_managed_identity: ManagedIdentityCredential (client_id only for a user-assigned identity);
- app_workload_identity: WorkloadIdentityCredential (its token file is named by AZURE_FEDERATED_TOKEN_FILE);
- app_azure_pipelines: AzurePipelinesCredential (a pipeline's service connection, with SYSTEM_ACCESSTOKEN).
Secrets are hidden from everything printed or saved, and nothing is printed while signing in.
"""

from azure.core.exceptions import ClientAuthenticationError

from csevals import credentials

# Each app method, and the auth setting credentials.py knows it by.
APP_METHODS = {
    "app_secret": "secret",
    "app_certificate": "certificate",
    "app_managed_identity": "managed_identity",
    "app_workload_identity": "workload_identity",
    "app_azure_pipelines": "azure_pipelines",
}


def credential_of(agent):
    """The azure-identity credential for the agent's [auth] method (one of APP_METHODS)."""
    table = dict(agent["settings"]["auth"])
    table["auth"] = APP_METHODS[table["method"]]
    return credentials.credential_for(table)


def get_token(agent, scope):
    """A token for scope, signed in as the agent's app."""
    try:
        return credential_of(agent).get_token(scope).token
    except ClientAuthenticationError as error:
        # azure-identity's message can be long; its first line says what went wrong.
        raise RuntimeError("sign-in: " + str(error).splitlines()[0]) from error
