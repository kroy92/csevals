"""Fault injection (PLAN.md step E6): each fault a live run can meet ends it with its documented exit code
(exit_codes.py) and a message that says what went wrong. Here the agent fails: it is the recorded quiz
(quiz_fakes.py) over the Agents SDK, made to fail on purpose. Nothing is called."""

import copy
import time
from types import SimpleNamespace

from live_fakes import recorded_agent
from quiz_fakes import RECORDING, live_quiz
from run_helpers import run_results

from csevals import cli, transport_sdk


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
