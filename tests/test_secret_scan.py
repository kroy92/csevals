"""The secret scan (PLAN.md step E6): after a live run, no file it wrote (shared or private, and the history)
and nothing it printed shows a token, a secret, an ID, an e-mail address or a test user's name.

The run is the recorded quiz (quiz_fakes.py) with made-up secrets planted where a real run meets them: in
the agent's replies, in the variables, and in what the judge wrote back. DeepEval scores the chat for real,
with the project's judge; only the judge's service is a fake. Nothing is called."""

import copy
import html
from pathlib import Path

from judge_fakes import form_filling_clients
from live_fakes import recorded_agent
from msal_fakes import TOKEN
from quiz_fakes import RECORDING, live_quiz
from run_helpers import set_column
from test_report import made_up_result

from csevals import cli, history, judges, junit, masking, scoring

# The real scoring and judges, kept before live_quiz puts a made-up scoring in their place.
SCORE_CHAT = scoring.score_chat
MAKE_JUDGE = judges.make_judge
NAME = "Test Learner"
EMAIL = "helpdesk@contoso.com"
GUID = "1f6c2a4e-8b3d-4c1a-9e2f-0a1b2c3d4e5f"
SIGN_IN_TOKEN = "eyJhbGciOiJub25lIn0.eyJzdWIiOiJ0ZXN0In0.c2lnbmF0dXJl"  # the shape of a real one


def planted_recording():
    """The recorded quiz, whose greeting also has the test user's name, an e-mail address, a token and IDs."""
    recording = copy.deepcopy(RECORDING)
    text = "Hello " + NAME + ". Write to " + EMAIL + " with any problem. Your key is " + SIGN_IN_TOKEN + "."
    extra = {"type": "message", "text": text, "id": GUID}
    extra["from"] = {"id": "agent-1", "aadObjectId": "2a7d3b5f-9c4e-4d2b-8f3a-1b2c3d4e5f60"}
    recording["turns"][0]["replies"].append(extra)
    return recording


def judged_by_a_talkative_judge(monkeypatch):
    """Score with DeepEval and the project's judge, which repeats the secrets in its reason."""
    reason = NAME + " (" + EMAIL + ") finished the quiz in conversation " + GUID + "."

    def make_judge(project_settings, workers):
        judge = MAKE_JUDGE(project_settings, workers)
        judge.client, judge.async_client = form_filling_clients({"score": 9, "reason": reason})
        return judge

    monkeypatch.setattr(scoring, "score_chat", SCORE_CHAT)
    monkeypatch.setattr(judges, "make_judge", make_judge)


def secrets_in(text):
    """What text shows that it should not: masking's own patterns and hidden values, and our planted ones."""
    text = html.unescape(text)  # the HTML report writes some characters as &...; codes
    found = masking.find_unmasked(text)
    for planted in [NAME, TOKEN, "environment-1", "cr123_quiz"]:
        if planted in text:
            found.append(planted)
    return found


def test_nothing_a_live_run_writes_or_prints_shows_a_secret(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(masking, "HIDDEN_VALUES", [])  # what this test hides is forgotten after it
    folder, fakes = live_quiz(monkeypatch, tmp_path, {})
    monkeypatch.setenv("QUIZ_TEST_USER_DISPLAY_NAME", NAME)  # agent.toml [privacy] hides it
    monkeypatch.setenv("COPILOTSTUDIOAGENT__TENANTID", "3c8e4a6b-0d5f-4e3c-9a4b-2c3d4e5f6a71")
    recorded_agent(monkeypatch, planted_recording(), {})
    judged_by_a_talkative_judge(monkeypatch)
    set_column(folder, "metrics", {"S1": "quiz_flow"})
    # The strictest case: the agent's words go into the shareable reports too.
    project_file = folder / "project.toml"
    text = project_file.read_text(encoding="utf-8")
    text = text.replace("share_chat_text = false", "share_chat_text = true")
    project_file.write_text(text, encoding="utf-8")
    assert cli.main(["run", str(folder), "--live", "--case", "S1"]) == 0

    written = []
    for path in sorted(folder.glob("runs/**/*")) + sorted(folder.glob("history/**/*")):
        if path.is_file():
            written.append(path)
            assert secrets_in(path.read_text(encoding="utf-8", errors="replace")) == [], str(path)
    assert secrets_in(capsys.readouterr().out) == []
    # The scan read the reports, the trace, the chat, the judge's saved call and DeepEval's own files.
    names = []
    for path in written:
        names.append(path.name)
    for name in ["report.html", "junit.xml", "quiz-S1-r1.txt", "results.jsonl", "quiz-S1-r1-1.json"]:
        assert name in names


def test_history_and_junit_mask_what_they_are_given(tmp_path):
    # In a run they get results that were masked when saved. They mask again, as the last line of defence.
    result = made_up_result("S1", "fail")
    result["reason"] = "Expected " + EMAIL + " in conversation " + GUID + "."
    history.add_results(tmp_path, [result])
    assert secrets_in((tmp_path / "history" / "results.jsonl").read_text(encoding="utf-8")) == []
    assert secrets_in(junit.junit_xml("run-1", [result])) == []


def test_the_saved_recordings_show_no_secret():
    # Recordings are committed with the code, so nothing secret may be left in them. GitHub's push protection
    # once found a key after an id's "@" in a handoff transcript, which masking now hides too.
    folder = Path(__file__).resolve().parent
    paths = sorted((folder.parent / "examples").rglob("recordings/*.json"))
    paths = paths + sorted((folder / "fixtures" / "recordings").glob("*.json"))
    assert len(paths) > 20
    for path in paths:
        assert masking.find_unmasked(path.read_text(encoding="utf-8")) == [], path.name
