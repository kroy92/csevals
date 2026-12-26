"""The judges' ledger: tokens add up for each kind of judge, the budget stops calls, and every call is saved
under its case's name."""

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

from csevals import judges, masking


def test_tokens_add_up_for_each_kind_of_judge(monkeypatch):
    judges.start_ledger(None, None)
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
    judges.start_ledger(250, None)
    judge = judge_named("claude", monkeypatch)
    judge.client, judge.async_client = fake_clients(claude_answer("Fine.", None))
    # Each call uses 120 tokens: 120, 240, then 360 is over the budget of 250.
    judge.generate("Question 1.")
    judge.generate("Question 2.")
    judge.generate("Question 3.")

    with pytest.raises(RuntimeError, match="budget is used up: 360 of 250 tokens"):
        judge.generate("Question 4.")
    assert len(judge.client.calls) == 3  # question 4 was never sent
    judges.start_ledger(None, None)


def test_workers_share_the_parallel_calls_and_the_budget(monkeypatch):
    monkeypatch.setenv("PYTEST_XDIST_WORKER_COUNT", "3")

    assert judge_named("sol", monkeypatch).parallel_calls == 3  # 10 calls for 3 workers
    assert judge_named("claude", monkeypatch).parallel_calls == 1  # 2 calls, but at least 1 each
    judges.start_ledger(3_000_000, None)
    assert judges.LEDGER["max_tokens"] == 1_000_000
    judges.start_ledger(None, None)


def test_each_judge_call_is_saved_masked_under_its_case(monkeypatch, tmp_path):
    masking.start_fresh()
    judges.start_ledger(None, tmp_path)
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
    judges.start_ledger(None, None)
