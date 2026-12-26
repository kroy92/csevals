"""csevals record, the details: what a draft row says about an error and a cited file, the draft file itself,
the exit code, a project with several agents, and a sign-in asked for when a person is at the keyboard."""

import csv
import shutil
from types import SimpleNamespace

from check_chats import HELLO, PROBLEMS, SUPPORT, message, trace_of
from live_fakes import recorded_agent
from msal_fakes import TEST_USER, fake_msal, signed_in_as
from run_helpers import QUIZ_VALUES, copy_example, keep_environment
from test_record import RECORDING

from csevals import cli, cli_record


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
