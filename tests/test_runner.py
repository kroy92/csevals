"""The runner: a replay of the quiz example plays, checks, triages and saves every case, and triage
(decision K5) on the 19 Nov run's judge scores. Nothing is called."""

import json
import os
import shutil
from pathlib import Path

import replay_transport
from run_helpers import find_unmasked, keep_environment

from csevals import cli, masking, project, runner, scoring, settings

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


QUIZ = project.load_agent(Path(__file__).resolve().parent.parent / "examples" / "quiz" / "agents" / "quiz")
CRITICAL = QUIZ["settings"]["triage"]["critical_phrases"]
REPLAYED = {"status": "replayed", "reason": ""}
NO_EVENTS = {"events": []}


def judged(case_id):
    """The judge scores saved with one of the 19 Nov recordings, each with its triage, by metric name."""
    path = QUIZ["folder"] / "recordings" / (case_id + ".json")
    scored = json.loads(path.read_text(encoding="utf-8"))["judged"]
    by_name = {}
    for metric in scored:
        runner.triage_metric(metric, CRITICAL)
        by_name[metric["name"].replace(" [Conversational GEval]", "")] = metric
    return scored, by_name


def status_and_why(result):
    """The status and the exit reason of a case_status result, like "fail, check failed"."""
    return result[0] + ", " + result[1]


def test_the_19_nov_scores_are_triaged():
    scored, s3 = judged("S3")
    assert s3["Dynamic quiz conversation"]["triage"] == "likely defect: 'even though'"
    assert s3["Knowledge Retention"]["triage"] == "likely defect: 'misstated'"
    assert s3["Role Adherence"]["triage"] == "likely defect: 'should have'"
    assert s3["Dynamic quiz conversation"]["critical_phrase"] == "even though"
    assert s3["Transcript grounding"]["triage"] == ""  # a score of 1.0 needs no review

    scored, s1 = judged("S1")
    assert s1["Dynamic quiz conversation"]["triage"] == "needs review"  # 0.9, and no critical phrase


def test_a_likely_defect_fails_a_critical_case_only():
    scored, s3 = judged("S3")
    reason = "Dynamic quiz conversation [Conversational GEval]: likely defect: 'even though'"

    status = runner.case_status(REPLAYED, NO_EVENTS, [], scored, "critical")
    assert status == ("fail", "likely defect", reason + " in a critical case")
    assert runner.case_status(REPLAYED, NO_EVENTS, [], scored, "major") == ("pass", "", "")


def test_the_first_problem_decides_the_status():
    low = {"name": "Grounding", "score": 0.5, "threshold": 0.75, "passed": False, "reason": "", "triage": ""}
    broken = {"name": "Grounding", "score": None, "threshold": 0.75, "passed": False, "reason": ""}
    broken["error"] = "the judge did not answer"
    check = {"check": "tools_all", "result": "fail", "reason": "Expected all of: Quiz. Used: none."}
    throttled = {"events": [{"turn": 2, "kind": "throttled", "detail": "GenAIToolPlannerRateLimitReached"}]}
    setup = {"status": "error", "reason": "There is no recording for this case."}
    stopped = {"status": "failed", "reason": "step 2 (press): 'Leadership' is not a choice on the card"}

    # Problems that are not the agent's fault come first, and they are errors, not failures.
    found = runner.case_status(REPLAYED, throttled, [check], [low], "major")
    assert status_and_why(found) == "error, throttled"
    found = runner.case_status(setup, NO_EVENTS, [check], [low], "major")
    assert status_and_why(found) == "error, setup error"
    found = runner.case_status(REPLAYED, NO_EVENTS, [check], [broken], "major")
    assert status_and_why(found) == "error, judge error"
    # Then the agent's own failures: the journey, the checks, then the metrics.
    found = runner.case_status(stopped, NO_EVENTS, [check], [low], "major")
    assert status_and_why(found) == "fail, journey failed"
    found = runner.case_status(REPLAYED, NO_EVENTS, [check], [low], "major")
    assert status_and_why(found) == "fail, check failed"
    expected = ("fail", "metric failed", "Grounding scored 0.5, below its threshold of 0.75")
    assert runner.case_status(REPLAYED, NO_EVENTS, [], [low], "major") == expected
