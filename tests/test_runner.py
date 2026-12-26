"""The runner: a replay of the quiz example plays, checks, triages and saves every case. Nothing is called."""

import json
import os
import shutil
from pathlib import Path

import replay_transport
from run_helpers import find_unmasked, keep_environment

from csevals import cli, masking, project, scoring, settings

HERE = Path(__file__).resolve().parent
EXAMPLE = HERE.parent / "examples" / "quiz"


def replay(tmp_path, monkeypatch, capsys, remove):
    """Copy the quiz example (without the files named in remove), replay it, and give back what happened."""
    keep_environment(monkeypatch)
    folder = tmp_path / "quiz"
    shutil.copytree(EXAMPLE, folder, ignore=shutil.ignore_patterns("runs", "history"))
    for name in remove:
        (folder / name).unlink()
    code = cli.main(["run", str(folder), "--replay", "--rubric", "R1 Quiz flow"])  # the three quiz sessions
    printed = capsys.readouterr().out
    run = list((folder / "runs").iterdir())[0]
    return code, printed, run, folder


def read_result(run, name):
    """One saved result record."""
    return json.loads((run / "share" / "results" / (name + ".json")).read_text(encoding="utf-8"))


def file_names(folder):
    """The names of the files in a folder, in order."""
    names = []
    for path in folder.iterdir():
        names.append(path.name)
    return sorted(names)


def test_a_replay_saves_three_results_and_three_masked_traces(tmp_path, monkeypatch, capsys):
    code, printed, run, folder = replay(tmp_path, monkeypatch, capsys, [])

    assert code == 1  # S1 and S3 fail
    assert "PASS 1 · FAIL 2" in printed
    assert file_names(run / "share" / "results") == ["quiz-S1-r1.json", "quiz-S2-r1.json", "quiz-S3-r1.json"]
    assert len(file_names(run / "share" / "traces")) == 6  # a .json and a readable .txt for each case
    assert read_result(run, "quiz-S2-r1")["status"] == "pass"
    assert read_result(run, "quiz-S3-r1")["status"] == "fail"
    history = (folder / "history" / "results.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(history) == 3
    for path in run.rglob("*.json"):
        assert find_unmasked(path.read_text(encoding="utf-8")) == [], path.name


def test_shared_files_leave_out_the_agents_words(tmp_path, monkeypatch, capsys):
    code, printed, run, folder = replay(tmp_path, monkeypatch, capsys, [])

    shared = (run / "share" / "traces" / "quiz-S3-r1.txt").read_text(encoding="utf-8")
    assert "Assessment Result" not in shared
    assert "(705 characters, not shared)" in shared
    for name in ["summary.md", "report.html", "junit.xml"]:
        assert "Assessment Result" not in (run / "share" / name).read_text(encoding="utf-8")
    private = (run / "private" / "traces" / "quiz-S3-r1.json").read_text(encoding="utf-8")
    assert "Assessment Result" in private

    # A case's transcript is named by path and sha256 only, the same sha256 as in the transcripts' manifest.
    manifest_path = EXAMPLE / "agents" / "quiz" / "data" / "transcripts" / "source_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = read_result(run, "quiz-S1-r1")["files"]
    assert files == [{"file": "data/transcripts/session_1.txt", "sha256": manifest[0]["text_sha256"]}]


def test_the_test_users_name_is_hidden_in_saved_files(tmp_path, monkeypatch, capsys):
    # agent.toml says the name is in QUIZ_TEST_USER_DISPLAY_NAME. Any text in the chat will do for the test:
    # here the session's title stands in for a name.
    masking.start_fresh()
    monkeypatch.setenv("QUIZ_TEST_USER_DISPLAY_NAME", "Customer-Centric Innovation")
    code, printed, run, folder = replay(tmp_path, monkeypatch, capsys, [])

    private = (run / "private" / "chats" / "quiz-S3-r1.json").read_text(encoding="utf-8")
    assert "Customer-Centric Innovation" not in private
    assert "<test user>" in private
    masking.start_fresh()


def test_a_case_without_a_recording_is_an_error(tmp_path, monkeypatch, capsys):
    code, printed, run, folder = replay(tmp_path, monkeypatch, capsys, ["agents/quiz/recordings/S2.json"])

    result = read_result(run, "quiz-S2-r1")
    assert result["status"] == "error"
    assert result["reason"] == "There is no recording for this case: agents/quiz/recordings/S2.json"


def test_without_saved_scores_an_offline_run_scores_only_tool_use():
    quiz = project.load_agent(EXAMPLE / "agents" / "quiz")
    case = quiz["case_files"][0]["rows"][0]["values"]
    recording = replay_transport.load_recording(HERE / "fixtures" / "recordings" / "quiz_session1_full.json")
    chat = {"turns": recording["turns"], "judged": None}

    scored = scoring.score_chat(quiz, case, chat, None)

    assert len(scored) == 1
    assert scored[0]["name"] == "Tool use"
    assert scored[0]["score"] == 1
    assert scored[0]["passed"]


def test_deepeval_saves_nothing_and_reads_only_the_runs_folder(tmp_path, monkeypatch):
    keep_environment(monkeypatch)
    monkeypatch.setenv("DEEPEVAL_RESULTS_FOLDER", str(tmp_path / "results"))
    settings.quiet_deepeval(tmp_path)
    assert os.environ["DEEPEVAL_FILE_SYSTEM"] == "READ_ONLY"
    assert "DEEPEVAL_RESULTS_FOLDER" not in os.environ
    assert os.environ["DEEPEVAL_CACHE_FOLDER"] == str(tmp_path / "deepeval")
