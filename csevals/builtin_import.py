"""Read a built-in evaluation export (the CSV from Copilot Studio's Evaluate tab) into csevals results.

Each row becomes one result for the agent "builtin", case Q1, Q2, ... in file order, with one grade per test
method. A row fails when a method failed, and is an error when a method had an error (the built-in
evaluation's problem, not the agent's), as in csevals runs.
"""

import csv

from csevals import __version__
from csevals.builtin_csv import METHOD_COLUMNS
from csevals.results import case_name


def read_export(path):
    """The rows of a built-in evaluation export, each with its methods as [type, result, passing, reason]."""
    # utf-8-sig also reads files saved by Excel, which start with an invisible "byte order mark".
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames is None or "question" not in reader.fieldnames:
            raise ValueError(str(path) + ": not a built-in evaluation export (it has no question column)")
        rows = []
        for values in reader:
            row = {"question": cell(values, "question"), "expectedResponse": cell(values, "expectedResponse")}
            row["actualResponse"] = cell(values, "actualResponse")
            row["methods"] = []
            number = 1
            while "testMethodType_" + str(number) in values:
                method = []
                for start in METHOD_COLUMNS:
                    method.append(cell(values, start + str(number)))
                if method[0] != "":
                    row["methods"].append(method)
                number = number + 1
            rows.append(row)
    return rows


def cell(values, column):
    """The text in one column of a row ("" when the row is shorter than the header)."""
    value = values.get(column)
    if value is None:
        return ""
    return value.strip()


def imported_result(run_id, number, row):
    """A csevals result (PLAN.md section 5.8) for one row of a built-in export."""
    grades = []
    status = "pass"
    reason = ""
    for method_type, outcome, passing, explanation in row["methods"]:
        if passing != "":
            explanation = explanation + " (passing score " + passing + ")"
        grades.append({"check": method_type, "result": outcome.lower(), "reason": explanation})
        # An Error is the built-in evaluation's problem, not the agent's, so it wins over a Fail.
        if outcome == "Error" and status != "error":
            status = "error"
            reason = method_type + ": " + explanation
        if outcome == "Fail" and status == "pass":
            status = "fail"
            reason = method_type + ": " + explanation
    result = {"run_id": run_id, "framework_version": __version__, "agent": "builtin"}
    result["case_id"] = "Q" + str(number)
    result["repeat"] = 1
    result["question"] = row["question"]
    result["expected_answer"] = row["expectedResponse"]
    result["rubric"] = "Built-in evaluation"
    result["transport"] = "built-in evaluation"
    result["status"] = status
    result["exit_reason"] = ""
    if status == "fail":
        result["exit_reason"] = "built-in method failed"
    if status == "error":
        result["exit_reason"] = "built-in error"
    result["reason"] = reason
    result["needs_review"] = False
    result["likely_defect"] = False
    result["severity"] = ""
    result["known_defect"] = ""
    result["journey"] = {"status": "imported", "reason": ""}
    result["grades"] = grades
    result["metrics"] = []
    result["timing"] = {"chat_s": 0, "judge_s": 0, "exchanges": 1, "messages": 1, "slowest_turn_ms": None}
    result["judge_tokens"] = 0
    result["files"] = []
    result["trace"] = "traces/" + case_name("builtin", result["case_id"], 1) + ".txt"
    result["flaky"] = False
    return result
