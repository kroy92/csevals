"""The azure-identity credential for an auth setting: azure_cli, managed_identity, azure_pipelines, and for
agents that sign in as an app also secret, certificate and workload_identity.

The judges (project.toml [judges.<name>]), the Dataverse reads (side_effects.toml) and app sign-ins
(auth_app.py) sign in this way. Building a credential calls nothing: the first token request does.
"""

from azure.identity import (
    AzureCliCredential,
    AzurePipelinesCredential,
    CertificateCredential,
    ClientSecretCredential,
    ManagedIdentityCredential,
    WorkloadIdentityCredential,
)

from csevals import settings

# Who a sign-in token is for: Foundry (the proof of concept's judges), and Azure AI services like Azure OpenAI
# and Content Safety.
FOUNDRY_SCOPE = "https://ai.azure.com/.default"
COGNITIVE_SERVICES_SCOPE = "https://cognitiveservices.azure.com/.default"


def credential_for(table):
    """The azure-identity credential for a table's auth setting (azure_cli when it has none)."""
    auth = table.get("auth", "azure_cli")
    if auth in ["secret", "certificate", "workload_identity"]:
        return app_credential(auth, table)
    if auth == "managed_identity" and "client_id" in table:
        return ManagedIdentityCredential(client_id=settings.get_value(table["client_id"]))
    if auth == "managed_identity":
        return ManagedIdentityCredential()
    if auth == "azure_pipelines":
        return AzurePipelinesCredential(
            tenant_id=settings.get_value(table["tenant_id"]),
            client_id=settings.get_value(table["client_id"]),
            service_connection_id=settings.get_value(table["service_connection_id"]),
            system_access_token=settings.get_secret("env:SYSTEM_ACCESSTOKEN"),
        )
    if "tenant_id" in table:
        # "az login --tenant <id> --allow-no-subscriptions" lists that tenant's account under the tenant's id,
        # so this picks the account of that tenant, as the proof of concept's Dataverse test does.
        return AzureCliCredential(subscription=settings.get_value(table["tenant_id"]))
    # azure_cli: the account signed in with "az login" on this computer.
    return AzureCliCredential()


def app_credential(auth, table):
    """An app registration's own credential: its secret, its certificate, or a workload identity."""
    tenant_id = settings.get_value(table["tenant_id"])
    client_id = settings.get_value(table["client_id"])
    if auth == "secret":
        # get_secret also hides the secret from everything printed or saved from now on.
        return ClientSecretCredential(tenant_id, client_id, settings.get_secret(table["secret"]))
    if auth == "certificate":
        # The path of a PEM file that holds the certificate and its private key.
        path = settings.get_value(table["certificate"])
        return CertificateCredential(tenant_id, client_id, certificate_path=path)
    # Its token file is named by AZURE_FEDERATED_TOKEN_FILE, which azure-identity reads by itself.
    return WorkloadIdentityCredential(tenant_id=tenant_id, client_id=client_id)
