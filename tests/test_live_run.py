"""csevals run --live, offline: a fake Agents SDK client plays the recorded Session 1 quiz, a fake MSAL holds
the test user's saved sign-in, and fakes stand in for the judge's scoring and for Dataverse (quiz_fakes.py).
What a live run does when something fails is in the test_faults files."""

import os
from pathlib import Path

from dataverse_fakes import FINISHED, SHUFFLED, STARTED, fake_dataverse, quiz_tables
from directline_fakes import fake_service
from judge_fakes import SCORE
from quiz_fakes import SAVED_ATTEMPT, live_quiz, set_quiz_values
from run_helpers import run_results, set_column
from sign_in_fakes import TEST_USER, TOKEN, fake_azure_sign_in, fake_msal, refused_credential, signed_in_as

from csevals import cli, credentials, live_chat, project, report, results, side_effects, transport_directline
from csevals.judges import FoundryGPT

QUIZ_FOLDER = Path(__file__).resolve().parent.parent / "examples" / "quiz" / "agents" / "quiz"


def test_a_live_run_chats_scores_and_reads_back_what_the_quiz_saved(monkeypatch, tmp_path):
    folder, fakes = live_quiz(monkeypatch, tmp_path, {})
    assert cli.main(["run", str(folder), "--live", "--case", "S1"]) == 0

    result = run_results(folder)["quiz-S1-r1"]
    assert result["status"] == "pass"
    assert result["transport"] == "agents_sdk"
    assert result["journey"]["status"] == "done"
    assert "seed" in result["journey"]  # the seed of its random answers
    # The journey went to the agent, signed in with the test user's saved sign-in.
    assert fakes["agent"]["tokens"] == [TOKEN]
    assert fakes["agent"]["sent"][0]["text"] == "Start assessment"
    # The project's judge scored the chat, and Dataverse was read back for the attempt the quiz saved.
    assert isinstance(fakes["judges"][0], FoundryGPT)
    assert result["metrics"][0]["name"] == SCORE["name"]
    grades = {}
    for grade in result["grades"]:
        grades[grade["check"]] = grade["result"]
    assert grades["tools_all"] == "pass"  # StartSessionAssessment, from the planner's events
    assert grades["side effect: quiz attempt saved"] == "pass"
    assert grades["side effect: answer key shuffled"] == "pass"
    run = results.run_from(project.load_project(folder), list((folder / "runs").iterdir())[0].name)
    assert run["project_folder"] == folder  # where the saved sign-in is looked up
    assert report.read_manifest(run)["mode"] == "live"
    # DeepEval got project.toml's time for one metric on one chat.
    assert os.environ["DEEPEVAL_PER_TASK_TIMEOUT_SECONDS_OVERRIDE"] == "1200"
    # The quiz example allows 8 messages a minute, so each message after the first waited 7.5 seconds.
    assert fakes["clock"]["waited"][0] == 7.5


def test_each_case_gets_a_new_judge(monkeypatch, tmp_path):
    # A judge's async parts belong to one event loop, and each case is scored in a new one.
    folder, fakes = live_quiz(monkeypatch, tmp_path, {})
    set_column(folder, "repeats", {"S1": "2"})
    assert cli.main(["run", str(folder), "--live", "--case", "S1"]) == 0
    assert len(fakes["judges"]) == 2
    assert fakes["judges"][0] is not fakes["judges"][1]


def test_a_chat_in_a_worker_never_asks_anyone_to_sign_in(monkeypatch, tmp_path):
    set_quiz_values(monkeypatch)
    happened = fake_msal(monkeypatch, [], signed_in_as(TEST_USER))
    quiz = project.load_agent(QUIZ_FOLDER)
    chat = live_chat.play_live(quiz, quiz["case_files"][0]["rows"][0]["values"], tmp_path)
    assert chat["journey"]["problem"] == "sign-in"
    assert chat["journey"]["reason"].endswith("run csevals signin")
    assert happened["device_flows"] == 0


def test_a_cases_one_message_over_direct_line(monkeypatch, tmp_path):
    # Every azure-identity sign-in is refused here, so a test that goes wrong can never reach Dataverse.
    monkeypatch.setattr(credentials, "credential_for", refused_credential)
    agent = project.load_agent(QUIZ_FOLDER)
    agent["settings"]["connection"] = {"transport": "directline", "token_endpoint": "env:FAQ_TOKEN_ENDPOINT"}
    agent["settings"]["auth"] = {"method": "directline_token_endpoint"}
    case = {"case_id": "M1", "message": "Hi", "locale": "fr-FR"}
    fake_service(monkeypatch, {"startConversation": [[1, "Bonjour"]]}, {})
    transport, chat, greeting = live_chat.open_chat(agent, case, tmp_path)
    assert chat["sign_in"] == {"mode": "", "token": "", "scope": ""}  # what its sign_in steps would use

    happened = fake_service(monkeypatch, {"startConversation": [[1, "Bonjour"]], "Hi": [[1, "Salut !"]]}, {})
    chat = live_chat.play_live(agent, case, tmp_path)
    assert chat["transport"] == "directline"
    assert chat["journey"]["status"] == "done"
    assert chat["turns"][1]["sent"] == {"type": "message", "text": "Hi"}
    assert chat["turns"][1]["replies"][0]["text"] == "Salut !"
    assert happened["requests"][2][3]["locale"] == "fr-FR"  # startConversation, in the case's locale
    # Not a take_quiz chat, so there is nothing to read back from Dataverse.
    assert side_effects.case_grades(agent, chat) == []


def test_dataverse_is_read_for_the_chats_own_time(monkeypatch):
    set_quiz_values(monkeypatch)
    fake_azure_sign_in(monkeypatch)
    asked = fake_dataverse(monkeypatch, quiz_tables([SAVED_ATTEMPT], SHUFFLED))
    chat = {"journey_name": "take_quiz", "started": STARTED, "finished": FINISHED}
    side_effects.case_grades(project.load_agent(QUIZ_FOLDER), chat)
    # From the chat's start to a minute after its end (10:16:30), for a save that ends just after it.
    assert "createdon ge 2026-12-23T10:15:00Z and createdon le 2026-12-23T10:17:30Z" in asked[1]

    # When Dataverse can't be read, one invalid grade says why; the chat itself is not failed for it.
    monkeypatch.setattr(credentials, "credential_for", refused_credential)
    reason = "Could not read Dataverse, so nothing was checked: "
    reason = reason + "AADSTS7000215: Invalid client secret provided."
    expected = {"check": "side effects", "result": "invalid", "reason": reason}
    assert side_effects.case_grades(project.load_agent(QUIZ_FOLDER), chat) == [expected]


def test_a_case_without_a_locale_uses_the_agents_connection_locale(monkeypatch, tmp_path):
    opened = []

    def fake_start(connection, auth, locale):
        opened.append(locale)
        return {}, []

    monkeypatch.setattr(transport_directline, "start", fake_start)
    connection = {"transport": "directline", "locale": "fr-FR"}
    agent = {"settings": {"connection": connection, "auth": {"method": "directline_secret"}}}
    live_chat.open_chat(agent, {"case_id": "L1"}, tmp_path)
    live_chat.open_chat(agent, {"case_id": "L2", "locale": "de-DE"}, tmp_path)
    del connection["locale"]
    live_chat.open_chat(agent, {"case_id": "L3"}, tmp_path)

    assert opened == ["fr-FR", "de-DE", ""]  # the case's own wins; with neither, the agent's own language
