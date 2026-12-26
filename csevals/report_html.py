"""report.html: a run as tables a person reads in a browser. Every text is masked first, then escaped."""

import html

from csevals import masking
from csevals.report_summary import counts_of, one_line
from csevals.results import case_name

STYLE = (
    "body{font-family:Segoe UI,Arial,sans-serif;margin:24px;color:#222}"
    "table{border-collapse:collapse;margin:6px 0 18px}th,td{border:1px solid #ccc;padding:4px 8px;"
    "text-align:left;vertical-align:top}th{background:#f2f2f2}"
)


def safe(text):
    """Text that is safe in HTML: masked first (a mask looks like <id-1>), then escaped."""
    return html.escape(masking.mask_text(str(text)))


def table(headers, rows):
    """An HTML table. Every cell is made safe here, so the callers pass plain text."""
    parts = ["<table><tr>"]
    for header in headers:
        parts.append("<th>" + safe(header) + "</th>")
    parts.append("</tr>")
    for row in rows:
        parts.append("<tr>")
        for value in row:
            if value is None:
                value = ""
            parts.append("<td>" + safe(value) + "</td>")
        parts.append("</tr>")
    parts.append("</table>")
    return "".join(parts)


def page(title, header_lines, run_results, traces, trend_rows):
    """The whole page: the header, a row per case, the rubrics, each case's details, and the trend."""
    parts = ["<!DOCTYPE html><html><head><meta charset='utf-8'><title>" + safe(title) + "</title>"]
    parts.append("<style>" + STYLE + "</style></head><body><h1>" + safe(title) + "</h1>")
    for line in header_lines:
        parts.append("<p>" + safe(line) + "</p>")
    parts.append("<h2>Cases</h2>" + case_table(run_results))
    parts.append("<h2>By rubric</h2>" + rubric_table(run_results))
    for result in run_results:
        parts.append(case_details(result, traces))
    parts.append("<h2>Trend</h2>" + trend_table(trend_rows) + "</body></html>")
    return "\n".join(parts)


def score_text(metric):
    """A metric's score with two decimals and its triage, or "invalid" when the case lacked its input."""
    if metric.get("invalid"):
        return "invalid"
    if metric["score"] is None:
        return "no score"
    text = str(round(metric["score"], 2))
    if metric.get("triage", "") != "":
        text = text + " (" + metric["triage"] + ")"
    return text


def case_table(run_results):
    """One row per case: its status, then each check's result and each metric's score."""
    names = []
    for result in run_results:
        for grade in result["grades"]:
            if grade["check"] not in names:
                names.append(grade["check"])
        for metric in result["metrics"]:
            if metric["name"] not in names:
                names.append(metric["name"])
    rows = []
    for result in run_results:
        row = [case_name(result["agent"], result["case_id"], result["repeat"]), result["status"]]
        for name in names:
            row.append(cell_for(result, name))
        rows.append(row)
    return table(["Case", "Status"] + names, rows)


def cell_for(result, name):
    """What a case got for one check (pass, fail or invalid) or one metric (its score); "" if not used."""
    for grade in result["grades"]:
        if grade["check"] == name:
            return grade["result"]
    for metric in result["metrics"]:
        if metric["name"] == name:
            return score_text(metric)
    return ""


def rubric_table(run_results):
    """For each rubric: how many cases, and how many ended each way or need review."""
    by_rubric = {}
    for result in run_results:
        if result["rubric"] not in by_rubric:
            by_rubric[result["rubric"]] = []
        by_rubric[result["rubric"]].append(result)
    rows = []
    for rubric in by_rubric:
        found = counts_of(by_rubric[rubric])
        row = [rubric, found["cases"], found["pass"], found["fail"], found["error"], found["xfail"]]
        rows.append(row + [found["xpass"], found["review"]])
    headers = ["Rubric", "Cases", "Pass", "Fail", "Error", "Known defect"]
    return table(headers + ["Known defect passed", "Needs review"], rows)


def case_details(result, traces):
    """One case in full: its reason, its checks, its scores, its tools and citations, and its timeline."""
    name = case_name(result["agent"], result["case_id"], result["repeat"])
    parts = ["<h2>" + safe(name + ": " + result["status"]) + "</h2>"]
    if result["reason"] != "":
        parts.append("<p>" + safe(result["reason"]) + "</p>")
    rows = []
    for grade in result["grades"]:
        rows.append([grade["check"], grade["result"], grade["reason"]])
    parts.append(table(["Check", "Result", "Reason"], rows))
    rows = []
    for metric in result["metrics"]:
        # The judge's reason is cut to 400 characters here; the result file keeps all of it.
        reason = one_line(metric["reason"], 400)
        rows.append([metric["name"], score_text(metric), metric["threshold"], reason])
    parts.append(table(["Metric", "Score", "Threshold", "Judge's reason"], rows))
    parts.append(tools_and_citations(traces.get(name)))
    parts.append("<p><a href='traces/" + safe(name) + ".txt'>Timeline of this chat</a></p>")
    # Every judge call of the case, its question and answer, is in the run's private folder (judges.py).
    # Results from before csevals counted them have no judge_calls.
    links = []
    for number in range(1, result.get("judge_calls", 0) + 1):
        path = "../private/judge_calls/" + name + "-" + str(number) + ".json"
        links.append("<a href='" + safe(path) + "'>" + str(number) + "</a>")
    if len(links) > 0:
        parts.append("<p>The judge's questions and answers (private): " + " ".join(links) + "</p>")
    return "\n".join(parts)


def tools_and_citations(trace):
    """The tools the planner used (arguments, outcome, time) and the citations, from the case's trace."""
    if trace is None:
        return ""
    rows = []
    for call in trace["tool_calls"]:
        turns = str(call["triggered_turn"])
        if call["finished_turn"] is not None:
            turns = turns + " to " + str(call["finished_turn"])
        rows.append([call["short_name"], call["arguments"], call["state"], call["execution_s"], turns])
    parts = [table(["Tool", "Arguments", "Outcome", "Seconds", "Turns"], rows)]
    rows = []
    for citation in trace["citations"]:
        rows.append([citation["turn"], citation["name"], citation["url"]])
    if len(rows) > 0:
        parts.append(table(["Turn", "Cited source", "Address"], rows))
    return "".join(parts)


def trend_table(trend_rows):
    """The last runs from history/trend.csv, oldest first."""
    rows = []
    for row in trend_rows:
        expected = str(int(row["pass"]) + int(row["xfail"])) + " of " + row["cases"]
        cells = [row["run_id"], row["date"], expected, row["pass_rate"], row["flaky"]]
        rows.append(cells + [row["needs_review"]])
    return table(["Run", "Started", "As expected", "Pass rate", "Flaky", "Needs review"], rows)
