"""App sign-in (credentials.py): each method builds its credential. Nothing reaches Entra ID."""

from types import SimpleNamespace

import pytest
from azure.core.exceptions import ClientAuthenticationError
from azure.identity import (
    AzurePipelinesCredential,
    ClientSecretCredential,
    ManagedIdentityCredential,
    WorkloadIdentityCredential,
)

from csevals import credentials, masking, validate_agent

SECRET = "made-up-app-secret-123"
PIPELINE_TOKEN = "made-up-pipeline-token"
APP_CREDENTIALS = [
    "ClientSecretCredential",
    "CertificateCredential",
    "WorkloadIdentityCredential",
    "ManagedIdentityCredential",
    "AzurePipelinesCredential",
]


def app_agent(method, more):
    """A made-up agent that signs in as an app with this method, plus more [auth] settings."""
    auth = {"method": method, "tenant_id": "env:APP_TENANT", "client_id": "env:APP_CLIENT"}
    for key in more:
        auth[key] = more[key]
    return {"name": "hr", "settings": {"auth": auth}}


def set_app_values(monkeypatch, tmp_path):
    """Made-up values for every variable the app methods read."""
    monkeypatch.setenv("APP_TENANT", "tenant-1")
    monkeypatch.setenv("APP_CLIENT", "client-1")
    monkeypatch.setenv("APP_SECRET", SECRET)
    monkeypatch.setenv("APP_CERTIFICATE", "C:/certificates/hr.pem")
    monkeypatch.setenv("APP_CONNECTION", "connection-1")
    monkeypatch.setenv("SYSTEM_ACCESSTOKEN", PIPELINE_TOKEN)
    token_file = tmp_path / "federated-token.txt"
    token_file.write_text("made-up-federated-token", encoding="utf-8")
    monkeypatch.setenv("AZURE_FEDERATED_TOKEN_FILE", str(token_file))


def test_each_method_builds_its_credential(monkeypatch, tmp_path):
    set_app_values(monkeypatch, tmp_path)
    kinds = {
        "app_secret": ClientSecretCredential,
        "app_managed_identity": ManagedIdentityCredential,
        "app_workload_identity": WorkloadIdentityCredential,
        "app_azure_pipelines": AzurePipelinesCredential,
    }
    more = {"secret": "env:APP_SECRET", "service_connection_id": "env:APP_CONNECTION"}
    for method in kinds:
        assert isinstance(credentials.agent_app_credential(app_agent(method, more)), kinds[method])


def test_each_method_gives_its_credential_the_right_values(monkeypatch, tmp_path):
    # Stand-ins keep what each credential was built with; a real CertificateCredential reads its file at once.
    set_app_values(monkeypatch, tmp_path)
    made = []

    def build(*args, **kwargs):
        made.append([list(args), kwargs])
        return SimpleNamespace()

    for name in APP_CREDENTIALS:
        monkeypatch.setattr(credentials, name, build)
    credentials.agent_app_credential(app_agent("app_secret", {"secret": "env:APP_SECRET"}))
    credentials.agent_app_credential(app_agent("app_certificate", {"certificate": "env:APP_CERTIFICATE"}))
    credentials.agent_app_credential(app_agent("app_workload_identity", {}))
    credentials.agent_app_credential({"name": "hr", "settings": {"auth": {"method": "app_managed_identity"}}})
    credentials.agent_app_credential(
        app_agent("app_azure_pipelines", {"service_connection_id": "env:APP_CONNECTION"})
    )

    pipelines = {"tenant_id": "tenant-1", "client_id": "client-1", "service_connection_id": "connection-1"}
    pipelines["system_access_token"] = PIPELINE_TOKEN
    assert made == [
        [["tenant-1", "client-1", SECRET], {}],
        [["tenant-1", "client-1"], {"certificate_path": "C:/certificates/hr.pem"}],
        [[], {"tenant_id": "tenant-1", "client_id": "client-1"}],
        [[], {}],  # a system-assigned managed identity needs no settings
        [[], pipelines],
    ]


def test_secrets_are_hidden_from_everything_printed(monkeypatch, tmp_path):
    set_app_values(monkeypatch, tmp_path)
    masking.start_fresh()
    credentials.agent_app_credential(app_agent("app_secret", {"secret": "env:APP_SECRET"}))
    credentials.agent_app_credential(
        app_agent("app_azure_pipelines", {"service_connection_id": "env:APP_CONNECTION"})
    )
    assert masking.mask_text(SECRET + " and " + PIPELINE_TOKEN) == "<secret> and <secret>"
    masking.start_fresh()


def test_a_token_or_the_reason_there_is_none(monkeypatch):
    def working(table):
        def get_token(scope):
            return SimpleNamespace(token="app-token-1")

        return SimpleNamespace(get_token=get_token)

    def refused(table):
        def get_token(scope):
            message = "AADSTS7000215: Invalid client secret provided.\nTrace ID: made-up"
            raise ClientAuthenticationError(message)

        return SimpleNamespace(get_token=get_token)

    agent = app_agent("app_secret", {"secret": "env:APP_SECRET"})
    scope = "https://api.powerplatform.com/.default"
    monkeypatch.setattr(credentials, "credential_for", working)
    assert credentials.app_token(agent, scope) == "app-token-1"
    monkeypatch.setattr(credentials, "credential_for", refused)
    with pytest.raises(RuntimeError, match=r"^sign-in: AADSTS7000215: Invalid client secret provided\.$"):
        credentials.app_token(agent, scope)


def test_csevals_check_names_what_each_app_method_needs():
    problems = []
    for method in ["app_secret", "app_certificate", "app_azure_pipelines", "app_managed_identity"]:
        settings = {"schema": 1, "connection": {"transport": "agents_sdk"}, "auth": {"method": method}}
        validate_agent.check_agent_file({"name": "hr", "settings": settings}, problems)
    where = "agents/hr/agent.toml [auth]: "
    assert problems == [
        where + "app_secret needs tenant_id",
        where + "app_secret needs client_id",
        where + "app_secret needs secret",
        where + "app_certificate needs tenant_id",
        where + "app_certificate needs client_id",
        where + "app_certificate needs certificate",
        where + "app_azure_pipelines needs tenant_id",
        where + "app_azure_pipelines needs client_id",
        where + "app_azure_pipelines needs service_connection_id",
    ]  # a managed identity needs nothing
