"""Fault injection (PLAN.md step E6) over Direct Line: the classic example's case C2 (one question) is run
live against a fake Direct Line service (directline_fakes.py) that fails on purpose. Each fault gives its
documented exit code (exit_codes.py) and message. Nothing is called, and nobody really waits."""

from directline_fakes import TOKEN_ENDPOINT, fake_service
from live_fakes import fake_azure_sign_in, fake_judge_service, no_waiting
from run_helpers import QUIZ_VALUES, copy_example, keep_environment, run_results

from csevals import cli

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
