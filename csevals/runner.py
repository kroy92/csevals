"""Run one case: play its chat, check it, score it, triage it, and save its result.

--replay plays each case's recording (agents/<agent>/recordings/<case_id>.json) as it happened, with the
judge scores saved in it, so nothing is called. --live chats with the agent (live_chat.py), scores the chat
with the judge, and reads back what the chat saved in Dataverse (side_effects.py).
csevals run (cli_run.py) calls run_case once for each case and repeat.

Triage (decision K5) says which judged scores a person should read: a score below 1.0 needs review. If the
judge's reason also has one of the agent's critical phrases (agent.toml [triage] critical_phrases, like "even
though"), it is a likely defect, and a likely defect fails a case whose severity is critical.
Import this module only after settings.quiet_deepeval(), because scoring imports DeepEval.
"""

import time
from pathlib import Path

from csevals import __version__, checks, judges, live_chat, results, scoring, side_effects
from csevals.exit_codes import BUDGET_USED_UP, journey_error
from csevals.trace import build_trace
from csevals.transport_replay import load_recording
from csevals.validate_cases import text_in


def play_chat(agent, case):
    """A case's chat: its recording, played as it happened, with the judge scores saved in it."""
    case_id = text_in(case, "case_id")
    path = Path(agent["folder"]) / "recordings" / (case_id + ".json")
    if not path.is_file():
        # An empty chat whose journey is a setup error, so the case is reported as an error, not a failure.
        missing = "There is no recording for this case: agents/" + agent["name"] + "/recordings/" + case_id
        journey = {"status": "error", "reason": missing + ".json"}
        turns = [{"note": "open a new chat", "replies": []}]
        return {"turns": turns, "journey": journey, "judged": None, "transport": "replay"}
    recording = load_recording(path)
    journey = {"status": "replayed", "reason": ""}
    chat = {"turns": recording["turns"], "journey": journey, "judged": recording.get("judged")}
    chat["transport"] = "replay"
    return chat


def run_case(run, agent, case, judge, custom, repeat):
    """Play, check, score and triage one repeat of a case, save its files, and give back its result."""
    # Step 1: play the chat (live, or its recording), then check it, and what a live chat saved.
    started = time.monotonic()
    if run["live"]:
        chat = live_chat.play_live(agent, case, run["project_folder"])
    else:
        chat = play_chat(agent, case)
    chat_seconds = time.monotonic() - started
    case_trace = build_trace(chat["turns"])
    grades = checks.run_checks(case, case_trace, custom)
    if run["live"]:
        grades = grades + side_effects.case_grades(agent, chat)

    # Step 2: score it, then triage each judged score with the agent's critical phrases.
    started = time.monotonic()
    used_before = judges.LEDGER["tokens"]
    judges.start_case(results.case_name(agent["name"], text_in(case, "case_id"), repeat))
    scored = []
    # A chat that never started (a setup error, like a missing recording) has nothing to score.
    if chat["journey"]["status"] != "error":
        scored = scoring.score_chat(agent, case, chat, judge)
    judge_seconds = time.monotonic() - started
    critical = agent["settings"].get("triage", {}).get("critical_phrases", [])
    for metric in scored:
        triage_metric(metric, critical)

    # Step 3: the verdict, and the record (PLAN.md section 5.8) saved with the case's trace.
    severity = text_in(case, "severity")
    if severity == "":
        severity = agent["settings"].get("defaults", {}).get("severity", "major")
    status, exit_reason, reason = case_status(chat["journey"], case_trace, grades, scored, severity)
    result = {"run_id": run["id"], "framework_version": __version__, "agent": agent["name"]}
    result["case_id"] = text_in(case, "case_id")
    result["repeat"] = repeat
    result["question"] = question_of(case)
    result["expected_answer"] = text_in(case, "expected_answer")
    result["rubric"] = text_in(case, "rubric")
    result["transport"] = chat["transport"]
    result["status"] = known_defect_status(status, text_in(case, "known_defect"))
    result["exit_reason"] = exit_reason
    result["reason"] = reason
    result["needs_review"] = False
    result["likely_defect"] = False
    for metric in scored:
        if metric["triage"] != "":
            result["needs_review"] = True
        if metric["critical_phrase"] != "":
            result["likely_defect"] = True
    result["severity"] = severity
    result["known_defect"] = text_in(case, "known_defect")
    result["journey"] = chat["journey"]
    result["grades"] = grades
    result["metrics"] = scored
    result["timing"] = results.timing_of(case_trace, chat_seconds, judge_seconds)
    result["judge_tokens"] = judges.LEDGER["tokens"] - used_before
    # Saved as private/judge_calls/<case>-1.json, -2.json, ...: the report links them.
    result["judge_calls"] = judges.LEDGER["saved"]
    result["files"] = results.file_refs(case, agent)
    result["trace"] = "traces/" + results.case_name(agent["name"], result["case_id"], repeat) + ".txt"
    result["flaky"] = False
    results.save_case(run, result, chat["turns"], case_trace)
    return result


def question_of(case):
    """What a case asks: its message, or for a journey its title (the "question" of the built-in export)."""
    if text_in(case, "message") != "":
        return text_in(case, "message")
    if text_in(case, "title") != "":
        return text_in(case, "title")
    return text_in(case, "case_id")


def known_defect_status(status, known_defect):
    """A known defect that fails is expected (xfail); one that passes (xpass) may be fixed: report it."""
    if known_defect == "":
        return status
    if status == "fail":
        return "xfail"
    if status == "pass":
        return "xpass"
    return status


def triage_metric(metric, critical_phrases):
    """Triage one judged score: set its triage ("", "needs review" or "likely defect: '<phrase>'") and its
    critical_phrase (the phrase found in the judge's reason, or "")."""
    metric["triage"] = ""
    metric["critical_phrase"] = ""
    if metric["score"] is None or metric["score"] >= 1.0:
        return
    metric["triage"] = "needs review"
    reason = str(metric.get("reason") or "").lower()
    for phrase in critical_phrases:
        if phrase.lower() in reason:
            metric["triage"] = "likely defect: '" + phrase + "'"
            metric["critical_phrase"] = phrase
            return


def case_status(journey, trace, grades, metrics, severity):
    """A case's status (pass, fail or error), why (exit_reason), and the first reason a person reads."""
    # Throttling and setup problems are not the agent's fault, so they are errors, never failures.
    for event in trace["events"]:
        if event["kind"] == "throttled":
            return "error", "throttled", "The agent hit a usage limit (" + event["detail"] + ")."
    if journey["status"] == "error":
        return "error", journey_error(journey), journey["reason"]
    for metric in metrics:
        # A spent token budget stops the judge; it has its own exit code (exit_codes.py).
        if metric.get("error") and BUDGET_USED_UP in metric["error"]:
            return "error", "budget", metric["name"] + ": " + metric["error"]
        if metric.get("error"):
            return "error", "judge error", metric["name"] + ": " + metric["error"]

    if journey["status"] == "failed":
        return "fail", "journey failed", journey["reason"]
    for grade in grades:
        if grade["result"] == "fail":
            return "fail", "check failed", grade["check"] + ": " + grade["reason"]
    return metric_status(metrics, severity)


def metric_status(metrics, severity):
    """Fail on a score below its threshold, or on a likely defect in a critical case; else pass."""
    for metric in metrics:
        if not metric["passed"]:
            below = " scored " + str(metric["score"]) + ", below its threshold of " + str(metric["threshold"])
            return "fail", "metric failed", metric["name"] + below
    if severity == "critical":
        for metric in metrics:
            if metric["critical_phrase"] != "":
                reason = metric["name"] + ": " + metric["triage"] + " in a critical case"
                return "fail", "likely defect", reason
    return "pass", "", ""
