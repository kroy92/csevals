"""Judge preflight and sign-in: checked before a run, without calling the model or showing any value."""

import copy

from azure.identity import AzureCliCredential, AzurePipelinesCredential, ManagedIdentityCredential
from judge_fakes import EXAMPLE

from csevals import credentials, judge_preflight, judges, masking, validate

NOT_SET = "is not set. Add it to the project's .env file or to the pipeline's variables."


def test_an_unknown_judge_stops_in_preflight():
    chosen = dict(EXAMPLE)
    chosen["judge"] = {"name": "gpt5"}
    assert judge_preflight.judge_problems(chosen) == ["project.toml [judge]: unknown judge 'gpt5'"]


def test_the_example_judge_is_ready_when_its_address_is_set(monkeypatch):
    monkeypatch.delenv("CONFIDENT_API_KEY", raising=False)
    monkeypatch.setenv("JUDGE_FOUNDRY_URL", "https://res.services.ai.azure.com")
    assert judge_preflight.judge_problems(EXAMPLE) == []

    monkeypatch.delenv("JUDGE_FOUNDRY_URL")
    problem = "project.toml [judges.sol] url: The environment variable JUDGE_FOUNDRY_URL " + NOT_SET
    assert judge_preflight.judge_problems(EXAMPLE) == [problem]

    monkeypatch.setenv("JUDGE_FOUNDRY_URL", "https://res.services.ai.azure.com")
    monkeypatch.setenv("CONFIDENT_API_KEY", "made-up")
    assert "would upload results to Confident AI" in judge_preflight.judge_problems(EXAMPLE)[0]


def test_each_sign_in_needs_its_settings(monkeypatch):
    for name in ["JUDGE_KEY", "SYSTEM_ACCESSTOKEN"]:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("AZURE_JUDGE_URL", "https://res.openai.azure.com")
    table = {"provider": "azure_openai", "url": "env:AZURE_JUDGE_URL", "deployment": "gpt-judge"}
    table["auth"] = "api_key"
    table["api_key"] = "env:JUDGE_KEY"
    assert judge_preflight.judge_problems({"judge": {"name": "az"}, "judges": {"az": table}}) == [
        "project.toml [judges.az]: needs api_version",
        "project.toml [judges.az] api_key: The environment variable JUDGE_KEY " + NOT_SET,
    ]

    table = {"provider": "foundry_gpt", "url": "env:AZURE_JUDGE_URL", "deployment": "gpt-6.2-sol"}
    table["auth"] = "azure_pipelines"
    assert judge_preflight.judge_problems({"judge": {"name": "ci"}, "judges": {"ci": table}}) == [
        "project.toml [judges.ci]: needs tenant_id",
        "project.toml [judges.ci]: needs client_id",
        "project.toml [judges.ci]: needs service_connection_id",
        "project.toml [judges.ci] auth: The environment variable SYSTEM_ACCESSTOKEN " + NOT_SET,
    ]


def test_each_sign_in_gives_its_credential(monkeypatch):
    assert isinstance(credentials.credential_for({}), AzureCliCredential)
    assert isinstance(credentials.credential_for({"auth": "managed_identity"}), ManagedIdentityCredential)

    masking.start_fresh()
    monkeypatch.setenv("CI_TENANT", "tenant-1")
    monkeypatch.setenv("CI_CLIENT", "client-1")
    monkeypatch.setenv("CI_CONNECTION", "connection-1")
    monkeypatch.setenv("SYSTEM_ACCESSTOKEN", "pipeline-token-1")
    # On a laptop, a tenant_id picks the Azure CLI account of that tenant (as the proof of concept does).
    assert credentials.credential_for({"tenant_id": "env:CI_TENANT"}).subscription == "tenant-1"
    table = {"auth": "azure_pipelines", "tenant_id": "env:CI_TENANT", "client_id": "env:CI_CLIENT"}
    table["service_connection_id"] = "env:CI_CONNECTION"
    assert isinstance(credentials.credential_for(table), AzurePipelinesCredential)
    # The pipeline's access token is a secret, so it is hidden from everything printed or saved.
    assert masking.mask_text("token pipeline-token-1") == "token <secret>"
    masking.start_fresh()


def test_an_api_key_judge_uses_the_key_and_hides_it(monkeypatch):
    masking.start_fresh()
    monkeypatch.setenv("AZURE_JUDGE_URL", "https://res.services.ai.azure.com")
    monkeypatch.setenv("JUDGE_KEY", "key-123")
    table = {"provider": "foundry_gpt", "url": "env:AZURE_JUDGE_URL", "deployment": "gpt-6.2-sol"}
    table["auth"] = "api_key"
    table["api_key"] = "env:JUDGE_KEY"
    judge = judges.make_judge({"judge": {"name": "k"}, "judges": {"k": table}})

    assert judge.client.api_key == "key-123"
    assert masking.mask_text("the key is key-123") == "the key is <secret>"
    masking.start_fresh()


def test_a_judge_key_written_into_the_file_is_refused():
    changed = copy.deepcopy(EXAMPLE)
    changed["judges"]["sol"]["api_key"] = "abc123"
    problems = []
    validate.check_project_file(changed, problems)
    problem = (
        "project.toml [judges.sol]: 'api_key' must be written as env:NAME (IDs and secrets stay out of files)"
    )
    assert problems == [problem]
