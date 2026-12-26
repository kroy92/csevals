"""The quiz example ready for csevals run --live, offline: a fake Agents SDK client plays the recorded
Session 1 quiz, a fake MSAL holds the test user's saved sign-in, and fakes stand in for the judge and for
Dataverse."""

from pathlib import Path

import replay_transport
from agent_fakes import no_waiting, recorded_agent
from dataverse_fakes import ATTEMPT, SHUFFLED, fake_dataverse, quiz_tables
from judge_fakes import fake_judge_service, fake_judging
from run_helpers import QUIZ_VALUES, copy_example, keep_environment
from sign_in_fakes import TEST_USER, fake_azure_sign_in, fake_msal, signed_in_as

from csevals import project, transport_directline, transport_sdk

HERE = Path(__file__).resolve().parent
RECORDING = replay_transport.load_recording(HERE / "fixtures" / "recordings" / "quiz_session1_full.json")
SAVED_ATTEMPT = {"contoso_assessmenttakenid": ATTEMPT, "contoso_score": 8, "contoso_percentage": 80}


def set_quiz_values(monkeypatch):
    """Made-up values for every variable the quiz example uses."""
    for name in QUIZ_VALUES:
        monkeypatch.setenv(name, QUIZ_VALUES[name])


def live_quiz(monkeypatch, tmp_path, failures):
    """A copy of the quiz example and the fakes a live run needs: the recorded quiz as the agent (failing
    as failures says), the test user's saved sign-in, the judge's scores, and Dataverse."""
    keep_environment(monkeypatch)
    set_quiz_values(monkeypatch)
    monkeypatch.delenv("CONFIDENT_API_KEY", raising=False)
    monkeypatch.setenv("CSEVALS_LIVE", "1")
    fakes = {"msal": fake_msal(monkeypatch, [TEST_USER], signed_in_as(TEST_USER))}
    fakes["agent"] = recorded_agent(monkeypatch, RECORDING, failures)
    fakes["judges"] = fake_judging(monkeypatch)
    fake_azure_sign_in(monkeypatch)
    fake_judge_service(monkeypatch, 200, '{"object": "list", "data": []}')
    fakes["dataverse"] = fake_dataverse(monkeypatch, quiz_tables([SAVED_ATTEMPT], SHUFFLED))
    fakes["clock"] = no_waiting(monkeypatch)
    return copy_example(tmp_path), fakes


def ready_project(monkeypatch, tmp_path):
    """A copy of the quiz example that passes the preflight: every variable set, the test user's sign-in
    saved, and a judge whose sign-in its service takes. Gives back the project and what the fakes saw."""
    folder = copy_example(tmp_path)
    set_quiz_values(monkeypatch)
    monkeypatch.delenv("CONFIDENT_API_KEY", raising=False)
    happened = fake_msal(monkeypatch, [TEST_USER], signed_in_as(TEST_USER))
    fake_azure_sign_in(monkeypatch)
    happened["judge_asked"] = fake_judge_service(monkeypatch, 200, '{"object": "list", "data": []}')

    def no_chat(connection, auth, locale):
        raise AssertionError("the preflight opened a chat")

    monkeypatch.setattr(transport_sdk, "start", no_chat)
    monkeypatch.setattr(transport_directline, "start", no_chat)
    return project.load_project(folder), happened
