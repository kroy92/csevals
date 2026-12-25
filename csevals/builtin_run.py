"""Make a csevals run from built-in evaluation rows (an Evaluation tab export, or csevals builtin-eval): one
result per row, saved like the results of csevals run, then the run's reports and its row in the trend."""

import time

from csevals import builtin_import, history, report, results


def make_run(loaded, rows, mode):
    """Make the run. Gives back the run and the text of its summary."""
    # Step 1: one result for each row, saved like the results of csevals run.
    started = time.time()
    run = results.run_from(loaded, time.strftime("%Y%m%d-%H%M%S") + "-builtin")
    run_results = []
    for number in range(len(rows)):
        result = builtin_import.imported_result(run["id"], number + 1, rows[number])
        save_imported(run, result, rows[number])
        run_results.append(result)

    # Step 2: what the run was, its history and its row in the trend, then the reports.
    options = {"agents": ["builtin"], "workers": "1", "cases": [], "rubric": "", "live": False}
    manifest = report.make_manifest(loaded, run, options, started, time.time() - started)
    manifest["mode"] = mode
    results.write_json(run["share"] / "run.json", manifest)
    history.add_results(loaded["folder"], run_results)
    row = report.trend_row(manifest, run_results)
    row["judge"] = "Copilot Studio built-in evaluation"
    history.add_trend_row(loaded["folder"], row)
    return run, report.write_reports(loaded["folder"], run)


def save_imported(run, result, row):
    """Save an imported result, and its question and answers as a short trace (whole only in private)."""
    name = results.case_name("builtin", result["case_id"], 1)
    answer = row["actualResponse"]
    shared_answer = answer
    if not run["share_chat_text"]:
        shared_answer = "(" + str(len(answer)) + " characters, not shared)"
    results.write_json(run["share"] / "results" / (name + ".json"), result)
    results.write_text(run["share"] / "traces" / (name + ".txt"), question_text(row, shared_answer))
    results.write_text(run["private"] / "traces" / (name + ".txt"), question_text(row, answer))


def question_text(row, answer):
    """The question, the expected answer and the agent's answer, for people to read."""
    text = "Question: " + row["question"] + "\n"
    text = text + "Expected answer: " + row["expectedResponse"] + "\n"
    return text + "Answer: " + answer + "\n"
