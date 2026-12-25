"""The judge ledger: tokens add up for each kind of judge, the budget stops calls, and every call is saved."""

import asyncio
import json

import pytest
from judge_fakes import (
    EvaluationResult,
    azure_client,
    azure_judge,
    claude_answer,
    fake_clients,
    gpt_answer,
    judge_named,
)

from csevals import judge_ledger, masking


def test_usage_adds_up_for_each_kind_of_judge(monkeypatch):
    judge_ledger.start(None, None)
    claude = judge_named("claude", monkeypatch)
    claude.client, claude.async_client = fake_clients(claude_answer("Fine.", None))
    claude.generate("First question.")
    claude.generate("Second question.")
    astra = judge_named("astra", monkeypatch)
    astra.client, astra.async_client = fake_clients(gpt_answer("Fine.", None))
    asyncio.run(astra.a_generate("A question."))
    azure = azure_judge(monkeypatch, azure_client('{"reason": "Matches.", "score": 8}'))
    answer, cost = azure.generate("A question.", schema=EvaluationResult)

    assert answer.score == 8
    # [calls, input tokens, output tokens, reasoning tokens] for each judge
    found = {}
    for name in judge_ledger.USAGE:
        usage = judge_ledger.USAGE[name]
        found[name] = [
            usage["calls"],
            usage["input_tokens"],
            usage["output_tokens"],
            usage["reasoning_tokens"],
        ]
    assert found == {"claude": [2, 200, 40, 0], "astra": [1, 300, 50, 30], "az": [1, 400, 60, 0]}
    assert judge_ledger.tokens_used() == 1050


def test_the_token_budget_stops_judge_calls(monkeypatch):
    judge_ledger.start(250, None)
    judge = judge_named("claude", monkeypatch)
    judge.client, judge.async_client = fake_clients(claude_answer("Fine.", None))
    # Each call uses 120 tokens: 120, 240, then 360 is over the budget of 250.
    judge.generate("Question 1.")
    judge.generate("Question 2.")
    judge.generate("Question 3.")

    with pytest.raises(RuntimeError, match="budget is used up: 360 of 250 tokens"):
        judge.generate("Question 4.")
    assert len(judge.client.calls) == 3  # question 4 was never sent
    judge_ledger.start(None, None)


def test_workers_share_the_parallel_calls_and_the_budget(monkeypatch):
    monkeypatch.setenv("PYTEST_XDIST_WORKER_COUNT", "3")

    assert judge_ledger.calls_per_worker(10) == 3
    assert judge_ledger.calls_per_worker(2) == 1
    assert judge_named("sol", monkeypatch).parallel_calls == 3
    judge_ledger.start(3_000_000, None)
    assert judge_ledger.RUN["max_tokens"] == 1_000_000
    judge_ledger.start(None, None)


def test_each_judge_call_is_saved_masked(monkeypatch, tmp_path):
    monkeypatch.delenv("PYTEST_XDIST_WORKER", raising=False)
    masking.start_fresh()
    judge_ledger.start(None, tmp_path)
    judge = judge_named("claude", monkeypatch)
    answer = claude_answer("", EvaluationResult(reason="Clear.", score=10))
    judge.client, judge.async_client = fake_clients(answer)

    question = "Chat 1b2c3d4e-0000-4000-8000-123456789abc with learner@example.com"
    judge.generate(question, schema=EvaluationResult)

    saved = json.loads((tmp_path / "main-call-1.json").read_text(encoding="utf-8"))
    assert saved["judge"] == "claude"
    assert saved["question"] == "Chat <id-1> with <email>"
    assert json.loads(saved["answer"]) == {"reason": "Clear.", "score": 10.0}
    judge_ledger.start(None, None)
