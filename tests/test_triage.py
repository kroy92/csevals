"""Triage (decision K5) on the 19 Nov run's judge scores, and the order a case's status is decided in."""

import json
from pathlib import Path

from csevals import project, runner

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
