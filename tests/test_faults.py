"""Fault injection (PLAN.md step E6): each fault a live run can meet ends it with its documented exit code
(exit_codes.py) and a message that says what went wrong. The agent is the recorded quiz over the Agents SDK
(quiz_fakes.py) or the classic example over a fake Direct Line service (directline_fakes.py), and the judge's
service is a fake (judge_fakes.py), each made to fail on purpose. Nothing is called."""

import copy
import time
from types import SimpleNamespace

from agent_fakes import no_waiting, recorded_agent
from directline_fakes import TOKEN_ENDPOINT, fake_service
from judge_fakes import failing_clients, fake_judge_service, form_filling_clients
from quiz_fakes import RECORDING, live_quiz
from run_helpers import QUIZ_VALUES, copy_example, keep_environment, run_results, set_column
from sign_in_fakes import fake_azure_sign_in

from csevals import cli, judges, scoring, transport_sdk


def run_s1(folder):
    """Run the quiz's case S1 live. Gives back the exit code and S1's result."""
    code = cli.main(["run", str(folder), "--live", "--case", "S1"])
    return code, run_results(folder)["quiz-S1-r1"]


def test_a_refused_sign_in_gives_3(monkeypatch, tmp_path):
    folder, fakes = live_quiz(monkeypatch, tmp_path, {"start": 401})
    code, result = run_s1(folder)
    assert code == 3
    assert result["exit_reason"] == "sign-in error"
    assert result["reason"].startswith("open a new chat: sign-in: the agent refused the sign-in (401)")
    assert fakes["judges"] == []  # a chat that never started is not scored


def test_an_expired_saved_sign_in_stops_the_run_before_any_chat(monkeypatch, tmp_path, capsys):
    folder, fakes = live_quiz(monkeypatch, tmp_path, {})
    fakes["msal"]["expired"] = True
    assert cli.main(["run", str(folder), "--live", "--case", "S1"]) == 3
    expired = "there is no saved sign-in for the agent's test user, or it has expired; run csevals signin"
    assert "Agent quiz: sign-in: " + expired in capsys.readouterr().out
    assert fakes["agent"]["tokens"] == []  # no chat was opened
    assert fakes["msal"]["device_flows"] == 0  # and nobody was asked to sign in


def test_opening_a_chat_is_tried_three_times_then_gives_4(monkeypatch, tmp_path):
    folder, fakes = live_quiz(monkeypatch, tmp_path, {"start": 429})
    waited = []

    def sleep(seconds):
        waited.append(seconds)

    monkeypatch.setattr(transport_sdk, "time", SimpleNamespace(monotonic=time.monotonic, sleep=sleep))
    code, result = run_s1(folder)
    assert code == 4
    assert result["exit_reason"] == "transport error"
    assert result["reason"] == "open a new chat: throttled: too many requests (429) (opening the chat, try 3)"
    assert waited == [5, 15]
    assert len(fakes["agent"]["tokens"]) == 3


def test_a_failed_or_throttled_turn_gives_4_and_is_never_sent_twice(monkeypatch, tmp_path):
    folder, fakes = live_quiz(monkeypatch, tmp_path / "failed", {"send 3": 503})
    code, result = run_s1(folder)
    assert code == 4
    assert result["exit_reason"] == "transport error"
    assert result["reason"].startswith("step 3 (press): service: the service failed (503)")
    # The agent may have acted on the third activity, so it was not sent again: that could change the test.
    assert len(fakes["agent"]["sent"]) == 3

    folder, fakes = live_quiz(monkeypatch, tmp_path / "throttled", {"send 2": 429})
    code, result = run_s1(folder)
    assert code == 4
    assert result["reason"].startswith("step 2 (press): throttled: too many requests (429)")
    assert len(fakes["agent"]["sent"]) == 2


def test_a_turn_that_runs_too_long_gives_4(monkeypatch, tmp_path):
    folder, fakes = live_quiz(monkeypatch, tmp_path, {"send 1": "slow"})
    agent_file = folder / "agents" / "quiz" / "agent.toml"
    text = agent_file.read_text(encoding="utf-8")
    agent_file.write_text(text.replace("turn_timeout_s = 120", "turn_timeout_s = 0.2"), encoding="utf-8")
    started = time.monotonic()
    code, result = run_s1(folder)
    assert code == 4
    assert result["exit_reason"] == "transport error"
    assert result["reason"] == "step 1 (send): timeout: the agent did not finish its reply in time"
    assert time.monotonic() - started < 30  # the minute-long turn was stopped after 0.2 seconds


def test_a_usage_limit_reply_is_an_error_not_the_agents_failure(monkeypatch, tmp_path):
    folder, fakes = live_quiz(monkeypatch, tmp_path, {})
    recording = copy.deepcopy(RECORDING)
    # Copilot Studio's reply when the environment has used up its generative requests for now.
    limit = "Try again later. Error Code: GenAIToolPlannerRateLimitReached Conversation Id: <id-1>"
    recording["turns"][1]["replies"] = [{"type": "message", "text": limit}]
    recorded_agent(monkeypatch, recording, {})
    code, result = run_s1(folder)
    assert code == 4
    assert result["status"] == "error"
    assert result["exit_reason"] == "throttled"
    assert result["reason"] == "The agent hit a usage limit (GenAIToolPlannerRateLimitReached)."


QUESTION = "When are you open?"
# The agent greets after a second and answers the question after two. Its greeting is read with polls 1 to 4
# (then it has been quiet for 3 seconds), so polls 5 and on are the question's turn.
PLAN = {"startConversation": [[1, "Hello, I'm CSE-Classic."]], QUESTION: [[2, "We are open 9 to 5."]]}
MADE_UP = '{"error": {"code": "MadeUp"}}'


def run_c2(monkeypatch, tmp_path, plan, failures):
    """Run the classic example's case C2 live, against a fake Direct Line service whose agent replies as
    plan says, and fails as failures says. Gives back the exit code, C2's result and what the service saw."""
    keep_environment(monkeypatch)
    monkeypatch.setenv("CSEVALS_LIVE", "1")
    monkeypatch.delenv("CONFIDENT_API_KEY", raising=False)
    monkeypatch.setenv("JUDGE_FOUNDRY_URL", QUIZ_VALUES["JUDGE_FOUNDRY_URL"])
    fake_azure_sign_in(monkeypatch)
    fake_judge_service(monkeypatch, 200, '{"object": "list", "data": []}')
    no_waiting(monkeypatch)
    happened = fake_service(monkeypatch, plan, failures)
    monkeypatch.setenv("CLASSIC_TOKEN_ENDPOINT", TOKEN_ENDPOINT)
    folder = copy_example(tmp_path, "classic")
    code = cli.main(["run", str(folder), "--live", "--agent", "classic", "--case", "C2"])
    return code, run_results(folder)["classic-C2-r1"], happened


def test_polls_are_tried_again_after_429_then_give_4(monkeypatch, tmp_path):
    failures = {}
    for poll in [5, 6, 7, 8]:
        failures["get activities " + str(poll)] = 429
    code, result, happened = run_c2(monkeypatch, tmp_path, PLAN, failures)
    assert code == 4
    assert result["exit_reason"] == "transport error"
    assert result["reason"] == "step 1 (send): throttled: too many requests (429): " + MADE_UP
    # Before each new try csevals waited as long as the service asked (Retry-After: 5 seconds).
    assert happened["sleeps"].count(5) == 3


def test_a_refused_message_is_never_sent_again_and_gives_4(monkeypatch, tmp_path):
    code, result, happened = run_c2(monkeypatch, tmp_path, PLAN, {"post activities 2": 429})
    assert code == 4
    assert result["reason"] == "step 1 (send): throttled: too many requests (429): " + MADE_UP
    # The service may have taken the question anyway, so it was posted once: the greeting's event, then it.
    assert happened["calls"].count("post activities") == 2


def test_a_token_refused_in_the_middle_of_a_chat_gives_3(monkeypatch, tmp_path):
    # An expired token is refused like this too (403, with the code TokenExpired).
    code, result, happened = run_c2(monkeypatch, tmp_path, PLAN, {"get activities 5": 403})
    assert code == 3
    assert result["exit_reason"] == "sign-in error"
    refused = "sign-in: the agent refused the sign-in (403); sign in again or check its access: " + MADE_UP
    assert result["reason"] == "step 1 (send): " + refused


def test_a_lost_network_or_a_silent_agent_gives_4(monkeypatch, tmp_path):
    failures = {}
    for poll in [5, 6, 7, 8]:
        failures["get activities " + str(poll)] = "no connection"
    code, result, happened = run_c2(monkeypatch, tmp_path / "network", PLAN, failures)
    assert code == 4
    down = "connection: could not reach Direct Line: made-up: the network is down"
    assert result["reason"] == "step 1 (send): " + down
    assert happened["sleeps"].count(2) == 3  # it tried again three times, 2 seconds apart

    silent = {"startConversation": PLAN["startConversation"]}  # it greets, then never answers
    code, result, happened = run_c2(monkeypatch, tmp_path / "silent", silent, {})
    assert code == 4
    assert result["reason"] == "step 1 (send): timeout: the agent did not finish its reply in time"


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
