"""A judge's settings, sign-in and preflight: checked before a run, without calling the model or showing any
value."""

import copy

from azure.identity import AzureCliCredential, AzurePipelinesCredential, ManagedIdentityCredential
from judge_fakes import EXAMPLE
from quiz_fakes import ready_project

from csevals import credentials, judges, masking, preflight, validate


def test_the_judge_must_be_one_of_the_judges():
    changed = copy.deepcopy(EXAMPLE)
    changed["judge"] = {"name": "gpt5"}
    problems = []
    validate.check_project_file(changed, problems)
    assert problems == ["project.toml [judge]: unknown judge 'gpt5'"]


def test_each_provider_and_sign_in_needs_its_settings():
    changed = copy.deepcopy(EXAMPLE)
    keyed = {"provider": "azure_openai", "url": "env:AZURE_JUDGE_URL", "deployment": "gpt-judge"}
    keyed["auth"] = "api_key"
    pipeline = {"provider": "foundry_gpt", "url": "env:AZURE_JUDGE_URL", "deployment": "gpt-6.2-sol"}
    pipeline["auth"] = "azure_pipelines"
    changed["judges"] = {"az": keyed, "ci": pipeline}
    changed["judge"] = {"name": "az"}
    problems = []
    validate.check_project_file(changed, problems)
    assert problems == [
        "project.toml [judges.az]: needs api_version",
        "project.toml [judges.az]: needs api_key",
        "project.toml [judges.ci]: needs tenant_id",
        "project.toml [judges.ci]: needs client_id",
        "project.toml [judges.ci]: needs service_connection_id",
    ]


def test_a_live_run_needs_a_judge_and_no_upload_to_confident_ai(monkeypatch, tmp_path):
    loaded, happened = ready_project(monkeypatch, tmp_path)
    monkeypatch.setenv("CONFIDENT_API_KEY", "made-up")
    found = preflight.preflight(loaded, False)
    assert found[0][0] == 3
    assert found[0][1].startswith(
        "CONFIDENT_API_KEY is set, so DeepEval would upload results to Confident AI."
    )

    monkeypatch.delenv("CONFIDENT_API_KEY")
    del loaded["settings"]["judge"]["name"]
    message = "project.toml [judge]: a live run needs a judge: its name, one of the [judges] tables"
    assert preflight.preflight(loaded, False) == [[3, message]]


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
    judge = judges.make_judge({"judge": {"name": "k"}, "judges": {"k": table}}, 1)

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
