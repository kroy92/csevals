"""Fault injection (PLAN.md step E6), the judge's side: a judge that can't be reached gives exit code 4, and
a token budget that runs out gives 5. The chat is the recorded quiz (quiz_fakes.py). DeepEval scores it for
real, with the project's own judge; only the judge's service is a fake (judge_fakes.py). Nothing is called."""

from judge_fakes import failing_clients, form_filling_clients
from quiz_fakes import live_quiz
from run_helpers import run_results, set_column

from csevals import cli, judges, scoring

# The real scoring and judges, kept before live_quiz puts a made-up scoring in their place.
SCORE_CHAT = scoring.score_chat
MAKE_JUDGE = judges.make_judge
FLOW = "Dynamic quiz conversation [Conversational GEval]"


def judged_quiz(monkeypatch, tmp_path, clients):
    """The quiz example, whose case S1 is scored by DeepEval with one metric (Dynamic quiz conversation) and
    the project's judge. The judge's service is clients: a client and an async client from judge_fakes.py."""
    folder, fakes = live_quiz(monkeypatch, tmp_path, {})
    set_column(folder, "metrics", {"S1": "quiz_flow"})

    def make_judge(project_settings, workers):
        judge = MAKE_JUDGE(project_settings, workers)
        judge.client, judge.async_client = clients
        return judge

    monkeypatch.setattr(scoring, "score_chat", SCORE_CHAT)
    monkeypatch.setattr(judges, "make_judge", make_judge)
    return folder


def test_a_judge_that_cant_be_reached_gives_4(monkeypatch, tmp_path):
    down = ConnectionError("made-up: the judge's service can't be reached")
    folder = judged_quiz(monkeypatch, tmp_path, failing_clients(down))
    assert cli.main(["run", str(folder), "--live", "--case", "S1"]) == 4
    result = run_results(folder)["quiz-S1-r1"]
    assert result["status"] == "error"
    assert result["exit_reason"] == "judge error"
    assert result["reason"] == FLOW + ": made-up: the judge's service can't be reached"


def test_a_used_up_token_budget_stops_the_judge_and_gives_5(monkeypatch, tmp_path):
    answer = {"score": 9, "reason": "The quiz went as planned."}
    folder = judged_quiz(monkeypatch, tmp_path, form_filling_clients(answer))
    set_column(folder, "repeats", {"S1": "2"})
    # A judge call is let through while some budget is left. Each one uses 350 tokens, so the first chat's
    # call goes over the budget of 300, and the second chat's call is never made.
    project_file = folder / "project.toml"
    text = project_file.read_text(encoding="utf-8").replace("3_000_000", "300")
    project_file.write_text(text, encoding="utf-8")
    assert cli.main(["run", str(folder), "--live", "--case", "S1"]) == 5

    found = run_results(folder)
    assert found["quiz-S1-r1"]["status"] == "pass"
    assert found["quiz-S1-r1"]["metrics"][0]["score"] == 0.9
    assert found["quiz-S1-r2"]["status"] == "error"
    assert found["quiz-S1-r2"]["exit_reason"] == "budget"
    used_up = "The judge token budget is used up: 350 of 300 tokens for this worker."
    assert found["quiz-S1-r2"]["reason"] == FLOW + ": " + used_up
