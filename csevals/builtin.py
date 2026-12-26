"""Copilot Studio's built-in evaluation (its Evaluate tab) next to csevals: its CSV, csevals runs made from
its results, and the parity report (docs/builtin-eval.md).

The Evaluate tab exports one row per test case: question, expectedResponse, actualResponse, then for each test
method N: testMethodType_N, result_N (Pass, Fail, Invalid or Error), passingScore_N and explanation_N.
csevals report writes a csevals run in these columns (--format builtin-csv), makes a csevals run from an
export (--import), and puts the two runs' verdicts side by side (--compare). Our checks and metrics that are
the same methods carry the built-in names (Microsoft's MetricType list in the Power Platform API).
"""

import csv
import io
import time

from csevals import __version__, report, results, similarity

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
# Only Pass and Fail are verdicts: an Error or Invalid is a problem with the test, not a judgment.
VERDICTS = ["Pass", "Fail"]


def export_rows(run_results, traces):
    """One row per case result: its question, expected and actual answer, and each method's result."""
    rows = []
    for result in run_results:
        name = results.case_name(result["agent"], result["case_id"], result["repeat"])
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


def make_run(loaded, rows, mode):
    """Make a csevals run from built-in evaluation rows: one result per row, saved like the results of csevals
    run, then the run's reports and its row in the trend. Gives back the run and the text of its summary."""
    # Step 1: one result for each row (agent "builtin", cases Q1, Q2, ... in row order).
    started = time.time()
    run = results.run_from(loaded, time.strftime("%Y%m%d-%H%M%S") + "-builtin")
    run_results = []
    for number in range(len(rows)):
        result = imported_result(run["id"], number + 1, rows[number])
        save_imported(run, result, rows[number])
        run_results.append(result)

    # Step 2: what the run was, its history and its row in the trend, then the reports.
    options = {"agents": ["builtin"], "workers": "1", "cases": [], "rubric": "", "live": False}
    manifest = report.make_manifest(loaded, run, options, started, time.time() - started)
    manifest["mode"] = mode
    results.write_json(run["share"] / "run.json", manifest)
    report.add_results(loaded["folder"], run_results)
    row = report.trend_row(manifest, run_results)
    row["judge"] = "Copilot Studio built-in evaluation"
    report.add_trend_row(loaded["folder"], row)
    return run, report.write_reports(loaded["folder"], run)


def imported_result(run_id, number, row):
    """A csevals result record (docs/how-csevals-works.md) for one row, with one grade per test method. A
    row fails when a method failed, and is an error when a method had an error (the built-in evaluation's
    problem)."""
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
    result["judge_calls"] = 0
    result["files"] = []
    result["trace"] = "traces/" + results.case_name("builtin", result["case_id"], 1) + ".txt"
    result["flaky"] = False
    return result


def save_imported(run, result, row):
    """Save an imported result, and its question and answers as a short trace (whole only in private)."""
    name = results.case_name("builtin", result["case_id"], 1)
    answer = row["actualResponse"]
    shared_answer = answer
    if not run["share_chat_text"]:
        shared_answer = "(" + str(len(answer)) + " characters, not shared)"
    question = "Question: " + row["question"] + "\nExpected answer: " + row["expectedResponse"] + "\n"
    results.write_json(run["share"] / "results" / (name + ".json"), result)
    results.write_text(
        run["share"] / "traces" / (name + ".txt"), question + "Answer: " + shared_answer + "\n"
    )
    results.write_text(run["private"] / "traces" / (name + ".txt"), question + "Answer: " + answer + "\n")


def verdicts_of(run_results):
    """Each question's methods and their results: {question: {method: [result, reason]}}."""
    found = {}
    for result in run_results:
        # A case run more than once is compared by its first repeat.
        if result.get("repeat", 1) != 1:
            continue
        methods = {}
        # Each method is [type, result, passing score, reason]; the passing score isn't compared.
        for method in methods_of(result):
            methods[method[0]] = [method[1], method[3]]
        found[result.get("question", "").strip()] = methods
    return found


def compare(ours, theirs):
    """For each method both runs used on a question: how often the verdicts agree, and where they don't."""
    methods = {}
    for question in theirs:
        if question not in ours:
            continue
        for method in theirs[question]:
            if method not in ours[question]:
                continue
            mine = ours[question][method]
            builtin = theirs[question][method]
            if method not in methods:
                methods[method] = {"compared": 0, "agree": 0, "different": []}
            if mine[0] not in VERDICTS or builtin[0] not in VERDICTS:
                continue
            methods[method]["compared"] = methods[method]["compared"] + 1
            if mine[0] == builtin[0]:
                methods[method]["agree"] = methods[method]["agree"] + 1
            else:
                methods[method]["different"].append([question, mine, builtin])
    return methods


def parity_text(our_run_id, builtin_run_id, ours, theirs):
    """The parity report as Markdown: a table of agreement per method, then every disagreement."""
    matched = 0
    for question in theirs:
        if question in ours:
            matched = matched + 1
    text = "# Parity: csevals and Copilot Studio's built-in evaluation\n\n"
    text = text + "csevals run " + our_run_id + " and built-in evaluation run " + builtin_run_id + ". "
    text = text + str(matched) + " of the built-in run's " + str(len(theirs)) + " questions are in both.\n\n"
    text = text + "| Method | Judged by both | Same verdict | Different |\n|---|---|---|---|\n"
    methods = compare(ours, theirs)
    for method in methods:
        counts = methods[method]
        text = text + "| " + method + " | " + str(counts["compared"]) + " | " + str(counts["agree"])
        text = text + " | " + str(len(counts["different"])) + " |\n"
    if len(methods) == 0:
        text = text + "| (no method was used by both runs) | 0 | 0 | 0 |\n"
    text = text + "\n## Different verdicts\n\n"
    found = False
    for method in methods:
        for question, mine, builtin in methods[method]["different"]:
            found = True
            text = text + "- " + method + ', "' + question + '": '
            text = text + "csevals " + mine[0] + " (" + mine[1] + "); "
            text = text + "built-in " + builtin[0] + " (" + builtin[1] + ")\n"
    if not found:
        text = text + "None.\n"
    return text
