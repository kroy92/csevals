"""The judges (judges.py): the proof of concept's judge tests, the ledger (tokens, the budget, each call
saved under its case's name), and a judge's settings, sign-in and preflight. No model is called."""

import asyncio
import copy
import json
from types import SimpleNamespace

import pytest
from azure.identity import AzureCliCredential, AzurePipelinesCredential, ManagedIdentityCredential
from judge_fakes import (
    EXAMPLE,
    EvaluationResult,
    azure_client,
    azure_judge,
    claude_answer,
    fake_clients,
    gpt_answer,
    judge_named,
)
from quiz_fakes import ready_project

from csevals import credentials, judges, masking, preflight, validate
from csevals.judges import FoundryClaude, FoundryGPT


def test_the_judge_setting_picks_the_right_judge(monkeypatch):
    claude = judge_named("claude", monkeypatch)
    assert isinstance(claude, FoundryClaude)
    assert claude.get_model_name() == "claude-opus-5-5-1"
    assert str(claude.client.base_url) == "https://res.services.ai.azure.com/anthropic/"
    assert judge_named("sonnet", monkeypatch).get_model_name() == "claude-sonnet-5-5"

    astra = judge_named("astra", monkeypatch)
    assert isinstance(astra, FoundryGPT)
    assert astra.deployment_name == "gpt-6.2-astra"
    assert astra.reasoning_effort == "max"
    assert str(astra.client.base_url) == "https://res.services.ai.azure.com/openai/v1/"
    sol = judge_named("sol", monkeypatch)
    assert sol.deployment_name == "gpt-6.2-sol"
    assert sol.reasoning_effort == "max"

    with pytest.raises(ValueError, match="Unknown judge 'other'"):
        judge_named("other", monkeypatch)


def test_astra_uses_max_reasoning_and_returns_the_schema(monkeypatch):
    judges.start_ledger(None, None, 1)
    judge = judge_named("astra", monkeypatch)
    answer = gpt_answer("", EvaluationResult(reason="Matches.", score=9))
    judge.client, judge.async_client = fake_clients(answer)

    result = judge.generate("Judge the conversation.", schema=EvaluationResult)

    assert result.score == 9
    sent = judge.client.calls[0]
    assert sent["model"] == "gpt-6.2-astra"
    assert sent["reasoning"] == {"effort": "max"}
    assert sent["text_format"] is EvaluationResult


def test_a_missing_structured_answer_is_an_error(monkeypatch):
    judges.start_ledger(None, None, 1)
    astra = judge_named("astra", monkeypatch)
    astra.client, astra.async_client = fake_clients(gpt_answer("", None))
    with pytest.raises(ValueError, match="structured evaluation result"):
        astra.generate("Judge the conversation.", schema=EvaluationResult)

    claude = judge_named("claude", monkeypatch)
    claude.client, claude.async_client = fake_clients(claude_answer("", None))
    with pytest.raises(ValueError, match="structured evaluation result"):
        claude.generate("Judge the conversation.", schema=EvaluationResult)


def test_claude_joins_its_text_parts(monkeypatch):
    judges.start_ledger(None, None, 1)
    judge = judge_named("claude", monkeypatch)
    answer = claude_answer("First.", None)
    answer.content.append(SimpleNamespace(type="text", text="Second."))
    judge.client, judge.async_client = fake_clients(answer)

    assert judge.generate("A plain prompt.") == "First.Second."


def test_the_async_judge_forwards_the_schema(monkeypatch):
    judges.start_ledger(None, None, 1)
    judge = judge_named("claude", monkeypatch)
    answer = claude_answer("", EvaluationResult(reason="Matches.", score=10))
    judge.client, judge.async_client = fake_clients(answer)

    result = asyncio.run(judge.a_generate("Judge the conversation.", schema=EvaluationResult))

    assert result.score == 10
    assert judge.async_client.calls[0]["output_format"] is EvaluationResult


def test_tokens_add_up_for_each_kind_of_judge(monkeypatch):
    judges.start_ledger(None, None, 1)
    claude = judge_named("claude", monkeypatch)
    claude.client, claude.async_client = fake_clients(claude_answer("Fine.", None))
    claude.generate("First question.")
    claude.generate("Second question.")
    assert judges.LEDGER["tokens"] == 240  # 100 in and 20 out, twice
    astra = judge_named("astra", monkeypatch)
    astra.client, astra.async_client = fake_clients(gpt_answer("Fine.", None))
    asyncio.run(astra.a_generate("A question."))
    assert judges.LEDGER["tokens"] == 590  # 300 in and 50 out (30 of them reasoning)
    azure = azure_judge(monkeypatch, azure_client('{"reason": "Matches.", "score": 8}'))
    answer, cost = azure.generate("A question.", schema=EvaluationResult)

    assert answer.score == 8
    assert judges.LEDGER["tokens"] == 1050  # 400 in and 60 out


def test_the_token_budget_stops_judge_calls(monkeypatch):
    judges.start_ledger(250, None, 1)
    judge = judge_named("claude", monkeypatch)
    judge.client, judge.async_client = fake_clients(claude_answer("Fine.", None))
    # Each call uses 120 tokens: 120, 240, then 360 is over the budget of 250.
    judge.generate("Question 1.")
    judge.generate("Question 2.")
    judge.generate("Question 3.")

    with pytest.raises(RuntimeError, match="budget is used up: 360 of 250 tokens"):
        judge.generate("Question 4.")
    assert len(judge.client.calls) == 3  # question 4 was never sent
    judges.start_ledger(None, None, 1)


def test_workers_share_the_parallel_calls_and_the_budget(monkeypatch):
    assert judge_named("sol", monkeypatch, 3).parallel_calls == 3  # 10 calls for 3 workers
    assert judge_named("claude", monkeypatch, 3).parallel_calls == 1  # 2 calls, but at least 1 each
    judges.start_ledger(3_000_000, None, 3)
    assert judges.LEDGER["max_tokens"] == 1_000_000
    judges.start_ledger(None, None, 1)


def test_each_judge_call_is_saved_masked_under_its_case(monkeypatch, tmp_path):
    masking.start_fresh()
    judges.start_ledger(None, tmp_path, 1)
    judges.start_case("quiz-S1-r1")
    judge = judge_named("claude", monkeypatch)
    answer = claude_answer("", EvaluationResult(reason="Clear.", score=10))
    judge.client, judge.async_client = fake_clients(answer)

    question = "Chat 1b2c3d4e-0000-4000-8000-123456789abc with learner@example.com"
    judge.generate(question, schema=EvaluationResult)
    judge.generate("A second question.", schema=EvaluationResult)

    saved = json.loads((tmp_path / "quiz-S1-r1-1.json").read_text(encoding="utf-8"))
    assert saved["question"] == "Chat <id-1> with <email>"
    assert json.loads(saved["answer"]) == {"reason": "Clear.", "score": 10.0}
    assert (tmp_path / "quiz-S1-r1-2.json").is_file()
    assert judges.LEDGER["saved"] == 2
    judges.start_ledger(None, None, 1)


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
