"""Triage (decision K5): which judged scores a person should read, and which look like real defects.

A score below 1.0 needs review. If the judge's reason also has one of the agent's critical phrases
(agent.toml [triage] critical_phrases, like "even though"), it is a likely defect, and a likely defect
fails a case whose severity is critical.
"""

from csevals.judge_ledger import BUDGET_USED_UP


def triage_metric(metric, critical_phrases):
    """The triage of one judged score: "", "needs review" or "likely defect: '<the phrase>'"."""
    if metric["score"] is None or metric["score"] >= 1.0:
        return ""
    reason = str(metric.get("reason") or "").lower()
    for phrase in critical_phrases:
        if phrase.lower() in reason:
            return "likely defect: '" + phrase + "'"
    return "needs review"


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


def journey_error(journey):
    """Why a journey ended as an error: a sign-in problem, another transport problem, or the test's setup."""
    # problem is the kind of a transport's problem (journeys.py); without one, the setup needs fixing.
    problem = journey.get("problem", "")
    if problem == "sign-in":
        return "sign-in error"
    if problem != "":
        return "transport error"
    return "setup error"


def metric_status(metrics, severity):
    """Fail on a score below its threshold, or on a likely defect in a critical case; else pass."""
    for metric in metrics:
        if not metric["passed"]:
            below = " scored " + str(metric["score"]) + ", below its threshold of " + str(metric["threshold"])
            return "fail", "metric failed", metric["name"] + below
    if severity == "critical":
        for metric in metrics:
            if metric["triage"].startswith("likely defect"):
                reason = metric["name"] + ": " + metric["triage"] + " in a critical case"
                return "fail", "likely defect", reason
    return "pass", "", ""
