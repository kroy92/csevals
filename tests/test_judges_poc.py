"""The proof of concept's judge tests, run against the csevals judges. No model is called."""

import asyncio
from types import SimpleNamespace

import pytest
from judge_fakes import EvaluationResult, claude_answer, fake_clients, gpt_answer, judge_named

from csevals import judge_ledger
from csevals.judge_claude import FoundryClaude
from csevals.judge_gpt import FoundryGPT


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
    judge_ledger.start(None, None)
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
    judge_ledger.start(None, None)
    astra = judge_named("astra", monkeypatch)
    astra.client, astra.async_client = fake_clients(gpt_answer("", None))
    with pytest.raises(ValueError, match="structured evaluation result"):
        astra.generate("Judge the conversation.", schema=EvaluationResult)

    claude = judge_named("claude", monkeypatch)
    claude.client, claude.async_client = fake_clients(claude_answer("", None))
    with pytest.raises(ValueError, match="structured evaluation result"):
        claude.generate("Judge the conversation.", schema=EvaluationResult)


def test_claude_joins_its_text_parts(monkeypatch):
    judge_ledger.start(None, None)
    judge = judge_named("claude", monkeypatch)
    answer = claude_answer("First.", None)
    answer.content.append(SimpleNamespace(type="text", text="Second."))
    judge.client, judge.async_client = fake_clients(answer)

    assert judge.generate("A plain prompt.") == "First.Second."


def test_the_async_judge_forwards_the_schema(monkeypatch):
    judge_ledger.start(None, None)
    judge = judge_named("claude", monkeypatch)
    answer = claude_answer("", EvaluationResult(reason="Matches.", score=10))
    judge.client, judge.async_client = fake_clients(answer)

    result = asyncio.run(judge.a_generate("Judge the conversation.", schema=EvaluationResult))

    assert result.score == 10
    assert judge.async_client.calls[0]["output_format"] is EvaluationResult
