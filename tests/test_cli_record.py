"""csevals record, offline: a fake Agents SDK client plays the recorded Session 1 quiz, and a fake Direct
Line service answers one question with a citation and quick replies. Nothing is judged. Also the details: the
draft row, the draft file, the exit code, several agents, and a sign-in asked for at the keyboard."""

import copy
import csv
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import replay_transport
from agent_fakes import recorded_agent
from check_chats import HELLO, PROBLEMS, SUPPORT, message, trace_of
from directline_fakes import fake_service
from run_helpers import QUIZ_VALUES, copy_example, find_unmasked, keep_environment, run_results
from sign_in_fakes import TEST_USER, fake_msal, signed_in_as

from csevals import cli, cli_record, masking

HERE = Path(__file__).resolve().parent
RECORDING = replay_transport.load_recording(HERE / "fixtures" / "recordings" / "quiz_session1_full.json")
QUESTION = "How long do I have to cancel?"
GOV_UK = {"name": "Accepting returns", "url": "https://www.gov.uk/accepting-returns-and-giving-refunds"}
ANSWER = {"type": "message", "text": "You have 14 days after the item arrives."}
CITATION = {"type": "https://schema.org/Message", "citation": [{"position": 1, "appearance": GOV_UK}]}
ANSWER["entities"] = [CITATION]
QUICK_REPLIES = [{"type": "imBack", "title": "Get a refund", "value": "Get a refund"}]
ANSWER["suggestedActions"] = {"actions": QUICK_REPLIES}


def quiz_to_record(monkeypatch, tmp_path, failures):
    """A copy of the quiz example whose agent plays the recorded quiz (failing as failures says), with the
    test user's saved sign-in. The greeting also has an e-mail address and a GUID, which must be hidden."""
    keep_environment(monkeypatch)
    for name in QUIZ_VALUES:
        monkeypatch.setenv(name, QUIZ_VALUES[name])
    monkeypatch.setenv("QUIZ_TEST_USER_DISPLAY_NAME", "Test Learner")  # agent.toml [privacy] hides it
    monkeypatch.setattr(masking, "HIDDEN_VALUES", [])  # what this test hides is forgotten after it
    monkeypatch.setenv("CSEVALS_LIVE", "1")
    fake_msal(monkeypatch, [TEST_USER], signed_in_as(TEST_USER))
    recording = copy.deepcopy(RECORDING)
    extra = {"type": "message", "text": "Hello Test Learner. Write to helpdesk@contoso.com with any problem."}
    extra["id"] = "1f6c2a4e-8b3d-4c1a-9e2f-0a1b2c3d4e5f"
    recording["turns"][0]["replies"].append(extra)
    return copy_example(tmp_path), recorded_agent(monkeypatch, recording, failures)


def read_draft(folder):
    """The rows of the copied quiz agent's draft_cases.csv."""
    with open(folder / "agents" / "quiz" / "draft_cases.csv", encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def test_a_recorded_case_is_saved_masked_where_replay_finds_it(monkeypatch, tmp_path):
    folder, agent = quiz_to_record(monkeypatch, tmp_path, {})
    assert cli.main(["record", str(folder), "--live", "--case", "S1"]) == 0
    assert agent["sent"][0]["text"] == "Start assessment"  # the case's own journey was played

    # The 19 Nov recording of S1 is replaced by the new chat, masked.
    text = (folder / "agents" / "quiz" / "recordings" / "S1.json").read_text(encoding="utf-8")
    assert find_unmasked(text) == []
    assert "Hello <test user>. Write to <email> with any problem." in text
    assert json.loads(text)["about"].endswith("over agents_sdk.")

    row = read_draft(folder)[0]
    assert row["case_id"] == "S1"
    assert row["tools_all"] == "StartSessionAssessment"
    assert row["expect_card_heading"] == "Which session category would you like to explore?"
    assert row["expect_buttons"] == "Continue; Submit Answer"
    assert row["expect_suggested"] == "Yes; No"
    assert row["expect_greeting"] == "yes"

    # Replaying the new recording finds the same tool, so S1's checks now run offline on the new chat.
    assert cli.main(["run", str(folder), "--replay", "--case", "S1"]) == 0
    grades = {}
    for grade in run_results(folder)["quiz-S1-r1"]["grades"]:
        grades[grade["check"]] = grade["result"]
    assert grades["tools_all"] == "pass"


def test_one_message_over_direct_line_gives_a_draft_case_that_passes_on_replay(monkeypatch, tmp_path, capsys):
    keep_environment(monkeypatch)
    monkeypatch.setenv("CSEVALS_LIVE", "1")
    folder = copy_example(tmp_path)
    path = folder / "agents" / "quiz" / "agent.toml"
    text = path.read_text(encoding="utf-8")
    direct_line = '[connection]\ntransport = "directline"\ntoken_endpoint = "env:FAQ_TOKEN_ENDPOINT"\n\n'
    direct_line = direct_line + '[auth]\nmethod = "directline_token_endpoint"\n\n'
    # The agent's own [connection] and [auth] tables come just before [defaults].
    start = text.index("[connection]")
    end = text.index("[defaults]")
    path.write_text(text[:start] + direct_line + text[end:], encoding="utf-8")
    plan = {"startConversation": [[1, "Hello! Ask me about refunds."]], QUESTION: [[2, ANSWER]]}
    fake_service(monkeypatch, plan, {})
    assert cli.main(["record", str(folder), "--live", "--message", QUESTION]) == 0
    assert 'message: "You have 14 days after the item arrives."' in capsys.readouterr().out  # the chat shown

    row = read_draft(folder)[0]
    assert row["case_id"].startswith("rec-")
    assert row["message"] == QUESTION
    assert row["expect_greeting"] == "yes"
    assert row["expect_citations"] == "1"
    assert row["expect_citation_source"] == "www.gov.uk"
    assert row["expect_suggested"] == "Get a refund"
    assert row["tools_all"] == ""

    # A person adds what the answer must say, copies the row into a cases file, and replays it.
    row["expect_text_any"] = "14 days"
    row["metrics"] = "none"
    cases_file = folder / "agents" / "quiz" / "cases" / "drafted.csv"
    with open(cases_file, "w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(row.keys()))
        writer.writeheader()
        writer.writerow(row)
    assert cli.main(["run", str(folder), "--replay", "--case", row["case_id"]]) == 0


def test_nothing_is_sent_until_the_command_and_the_agent_are_ready(monkeypatch, tmp_path, capsys):
    folder, agent = quiz_to_record(monkeypatch, tmp_path, {})
    assert cli.main(["record", str(folder), "--message", "Hi"]) == 2  # no --live
    monkeypatch.delenv("CSEVALS_LIVE")
    assert cli.main(["record", str(folder), "--live", "--message", "Hi"]) == 2
    monkeypatch.setenv("CSEVALS_LIVE", "1")
    assert cli.main(["record", str(folder), "--live"]) == 2  # nothing to send
    assert cli.main(["record", str(folder), "--live", "--message", "Hi", "--case", "S1"]) == 2
    assert cli.main(["record", str(folder), "--live", "--case", "S9"]) == 2
    assert cli.main(["record", str(folder), "--live", "--message", "Hi", "--agent", "faq"]) == 2

    monkeypatch.delenv("COPILOTSTUDIOAGENT__SCHEMANAME")
    assert cli.main(["record", str(folder), "--live", "--message", "Hi"]) == 3
    assert "The environment variable COPILOTSTUDIOAGENT__SCHEMANAME is not set." in capsys.readouterr().out
    assert agent["tokens"] == []  # no chat was opened
    assert not (folder / "agents" / "quiz" / "draft_cases.csv").exists()


def test_a_refused_chat_saves_nothing_and_a_failed_turn_keeps_the_turns_before_it(monkeypatch, tmp_path):
    folder, agent = quiz_to_record(monkeypatch, tmp_path / "refused", {"start": 401})
    saved = folder / "agents" / "quiz" / "recordings" / "S1.json"
    before = saved.read_text(encoding="utf-8")
    assert cli.main(["record", str(folder), "--live", "--case", "S1"]) == 3
    assert saved.read_text(encoding="utf-8") == before
    assert not (folder / "agents" / "quiz" / "draft_cases.csv").exists()

    folder, agent = quiz_to_record(monkeypatch, tmp_path / "failed", {"send 3": 503})
    assert cli.main(["record", str(folder), "--live", "--case", "S1"]) == 4
    # The greeting and the two turns before the failed step are kept, so the chat can still be looked at.
    turns = json.loads((folder / "agents" / "quiz" / "recordings" / "S1.json").read_text(encoding="utf-8"))
    assert len(turns["turns"]) == 3
    assert len(read_draft(folder)) == 1


def test_a_draft_notes_an_error_reply_and_a_cited_file():
    row = cli_record.draft_row({"case_id": "E1", "message": "Break something"}, PROBLEMS)
    assert row["expect_no_error"] == "no"
    assert row["expect_sign_in_card"] == "yes"
    # Fallback's default message, then a handoff and the end of the chat.
    row = cli_record.draft_row({"case_id": "H1", "message": "Talk to a person"}, SUPPORT)
    assert row["expect_fallback"] == "yes"
    assert row["expect_handoff"] == "yes"
    assert row["expect_end_of_conversation"] == "yes"

    answer = message("Return it within 60 days [1].")
    policy = {"position": 1, "appearance": {"name": "returns-policy.txt"}}  # a file has no web address
    answer["entities"] = [{"type": "https://schema.org/Message", "citation": [policy]}]
    row = cli_record.draft_row({"case_id": "R1"}, trace_of([HELLO, [answer]]))
    assert row["expect_citation_source"] == "returns-policy.txt"
    assert "expect_no_error" not in row


def test_the_draft_file_is_masked_and_has_its_column_names_once(tmp_path):
    cli_record.add_draft(
        {"folder": tmp_path}, {"case_id": "rec-1", "message": "Mail me at learner@contoso.com"}
    )
    cli_record.add_draft({"folder": tmp_path}, {"case_id": "rec-2", "message": "Hi"})
    with open(tmp_path / "draft_cases.csv", encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 2
    assert rows[0]["message"] == "Mail me at <email>"
    assert rows[1]["case_id"] == "rec-2"


def test_the_exit_code_follows_how_the_chat_ended():
    assert cli_record.exit_code_of({"status": "done", "reason": ""}) == 0
    assert cli_record.exit_code_of({"status": "failed", "reason": "step 2 (expect_card)"}) == 1
    assert cli_record.exit_code_of({"status": "error", "reason": "abort_if_text"}) == 2
    assert cli_record.exit_code_of({"status": "error", "reason": "refused", "problem": "sign-in"}) == 3
    assert cli_record.exit_code_of({"status": "error", "reason": "too slow", "problem": "timeout"}) == 4


def test_a_project_with_several_agents_needs_agent(monkeypatch, tmp_path, capsys):
    keep_environment(monkeypatch)
    monkeypatch.setenv("CSEVALS_LIVE", "1")
    folder = copy_example(tmp_path)
    shutil.copytree(folder / "agents" / "quiz", folder / "agents" / "quiz2")
    path = folder / "agents" / "quiz2" / "agent.toml"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace('name = "quiz"', 'name = "quiz2"'), encoding="utf-8")
    path = folder / "project.toml"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace('agents = ["quiz"]', 'agents = ["quiz", "quiz2"]'), encoding="utf-8")

    assert cli.main(["record", str(folder), "--live", "--message", "Hi"]) == 2
    assert "This project has several agents: choose one with --agent." in capsys.readouterr().out


def person_is_there():
    """Stands in for sys.stdin.isatty(): a person is at the keyboard."""
    return True


def test_a_person_at_the_keyboard_is_asked_to_sign_in_first(monkeypatch, tmp_path):
    keep_environment(monkeypatch)
    for name in QUIZ_VALUES:
        monkeypatch.setenv(name, QUIZ_VALUES[name])
    monkeypatch.setenv("CSEVALS_LIVE", "1")
    happened = fake_msal(monkeypatch, [], signed_in_as(TEST_USER))  # no saved sign-in yet
    agent = recorded_agent(monkeypatch, RECORDING, {})
    monkeypatch.setattr(cli_record.sys, "stdin", SimpleNamespace(isatty=person_is_there))
    folder = copy_example(tmp_path)

    assert cli.main(["record", str(folder), "--live", "--message", "Start assessment"]) == 0
    assert happened["device_flows"] == 1  # asked once, before the chat, then saved
    assert agent["sent"][0]["text"] == "Start assessment"
