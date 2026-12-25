"""The built-in evaluation's CSV: a csevals run written in the columns of its export (builtin_import.py reads
one back).

Copilot Studio's Evaluate tab exports one row per test case: question, expectedResponse, actualResponse, then
for each test method N: testMethodType_N, result_N (Pass, Fail, Invalid or Error), passingScore_N and
explanation_N. Our checks and metrics that are the same methods get the built-in names (Microsoft's MetricType
list in the Power Platform API); the others keep their own names.
"""

import csv
import io

from csevals import similarity
from csevals.results import case_name

# Our checks and metrics that are built-in methods, by our name, and the built-in name of each.
BUILTIN_NAMES = {
    "expect_text_all": "AllKeywordMatch",
    "expect_text_any": "AnyKeywordMatch",
    "expect_exact": "ExactMatch",
    "text_match_min": "TextSimilarity",
    "tools_all": "CapabilityUse",
    "tools_any": "CapabilityUse",
    "Tool use": "CapabilityUse",
    "Answer quality": "GeneralQuality",
    "Meaning match": "CompareMeaning",
}
METHOD_COLUMNS = ["testMethodType_", "result_", "passingScore_", "explanation_"]


def export_rows(run_results, traces):
    """One row per case result: its question, expected and actual answer, and each method's result."""
    rows = []
    for result in run_results:
        name = case_name(result["agent"], result["case_id"], result["repeat"])
        # Runs from before step A16 did not keep the question, so their case id stands in for it.
        row = {"question": result.get("question", result["case_id"])}
        row["expectedResponse"] = result.get("expected_answer", "")
        # The shared trace already leaves the agent's words out when the project does not share them.
        row["actualResponse"] = ""
        if name in traces:
            row["actualResponse"] = similarity.answer_of(traces[name])
        row["methods"] = methods_of(result)
        rows.append(row)
    return rows


def methods_of(result):
    """Each check and metric of a result as [type, result, passing score, explanation]."""
    methods = []
    for grade in result["grades"]:
        outcome = grade["result"].capitalize()  # pass becomes Pass, as in the built-in export
        methods.append([BUILTIN_NAMES.get(grade["check"], grade["check"]), outcome, "", grade["reason"]])
    for metric in result["metrics"]:
        outcome = "Fail"
        explanation = metric["reason"]
        if metric.get("error"):
            outcome = "Error"
            explanation = metric["error"]
        elif metric.get("invalid"):
            outcome = "Invalid"
        elif metric["passed"]:
            outcome = "Pass"
        # Our thresholds go from 0 to 1; the built-in passing scores from 0 to 100.
        passing = str(round(metric["threshold"] * 100))
        methods.append([BUILTIN_NAMES.get(metric["name"], metric["name"]), outcome, passing, explanation])
    return methods


def export_text(rows):
    """The rows as CSV text, with method columns for the row that has the most methods."""
    most = 0
    for row in rows:
        if len(row["methods"]) > most:
            most = len(row["methods"])
    columns = ["question", "expectedResponse", "actualResponse"]
    for number in range(1, most + 1):
        for start in METHOD_COLUMNS:
            columns.append(start + str(number))

    # A StringIO is a text file kept in memory: the csv writer writes into it, then we take its text.
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(columns)
    for row in rows:
        cells = [row["question"], row["expectedResponse"], row["actualResponse"]]
        for method in row["methods"]:
            cells = cells + method
        while len(cells) < len(columns):
            cells.append("")
        writer.writerow(cells)
    return output.getvalue()
