"""The built-in evaluation (builtin.py): a run exported in its CSV columns, an export read back into a run,
its reports and the trend, and the parity report of csevals' verdicts next to the built-in evaluation's.
fixtures/builtin_export.csv is made up, in the columns Copilot Studio exports."""

import csv
from pathlib import Path

import pytest
from run_helpers import copy_example, find_unmasked, keep_environment

from csevals import builtin, cli, report, results

SAMPLE = Path(__file__).resolve().parent / "fixtures" / "builtin_export.csv"
FIRST_COLUMNS = ["question", "expectedResponse", "actualResponse"]
FIRST_COLUMNS = FIRST_COLUMNS + ["testMethodType_1", "result_1", "passingScore_1", "explanation_1"]


def read_csv(path):
    """The header and the rows of a CSV file."""
    with open(path, newline="", encoding="utf-8") as file:
        rows = list(csv.reader(file))
    return rows[0], rows[1:]


def methods(header, row):
    """The methods of one exported row, as {type: [result, passing score, explanation]}."""
    found = {}
    number = 1
    while "testMethodType_" + str(number) in header:
        start = header.index("testMethodType_" + str(number))
        if row[start] != "":
            found[row[start]] = [row[start + 1], row[start + 2], row[start + 3]]
        number = number + 1
    return found


def replay_and_export(tmp_path, monkeypatch):
    """Replay a copy of the quiz example and export the run. Gives back the project and run folders."""
    keep_environment(monkeypatch)
    folder = copy_example(tmp_path)
    cli.main(["run", str(folder), "--replay", "--rubric", "R1 Quiz flow"])  # the three quiz sessions
    assert cli.main(["report", str(folder / "runs" / "latest"), "--format", "builtin-csv"]) == 0
    return folder, list((folder / "runs").iterdir())[0]


def test_a_run_exports_in_the_builtin_evaluations_columns(tmp_path, monkeypatch, capsys):
    folder, run = replay_and_export(tmp_path, monkeypatch)
    assert "Built-in evaluation CSV: runs/" + run.name + "/share/builtin.csv" in capsys.readouterr().out

    header, rows = read_csv(run / "share" / "builtin.csv")
    assert header[:7] == FIRST_COLUMNS
    assert len(rows) == 3
    assert rows[0][0] == "Session 1"  # a journey's question is its title
    assert rows[0][2].endswith(" characters, not shared)")  # the quiz project shares no agent words
    s1 = methods(header, rows[0])
    assert s1["CapabilityUse"][0] == "Pass"  # tools_all is the built-in Capability use
    assert "tools_all" not in s1
    assert s1["no_card_after"][0] == "Fail"  # checks with no built-in method keep their own names
    assert s1["Dynamic quiz conversation [Conversational GEval]"][:2] == ["Pass", "75"]
    assert find_unmasked((run / "share" / "builtin.csv").read_text(encoding="utf-8")) == []


def test_an_export_reads_back_with_the_same_verdicts(tmp_path, monkeypatch):
    folder, run = replay_and_export(tmp_path, monkeypatch)
    rows = builtin.read_export(run / "share" / "builtin.csv")
    statuses = []
    for number in range(len(rows)):
        statuses.append(builtin.imported_result("test", number + 1, rows[number])["status"])
    assert statuses == ["fail", "pass", "fail"]  # S1, S2 and S3, as csevals found them


def test_a_builtin_export_imports_into_a_run_its_reports_and_the_trend(tmp_path, monkeypatch, capsys):
    keep_environment(monkeypatch)
    folder = copy_example(tmp_path)
    assert cli.main(["report", str(folder), "--import", str(SAMPLE)]) == 0
    assert "GeneralQuality: Seems relevant; Seems incomplete" in capsys.readouterr().out

    run = list((folder / "runs").iterdir())[0]
    assert run.name.endswith("-builtin")
    imported = results.read_results(results.run_at(run))
    statuses = []
    for result in imported:
        statuses.append(result["status"])
    assert statuses == ["pass", "fail", "pass", "error"]  # an Invalid method does not fail the case
    assert imported[0]["grades"][1]["reason"].endswith("(passing score 70)")
    assert len(imported[1]["grades"]) == 1  # the empty columns of the second method are not a method
    assert report.last_trend_rows(folder, 10)[-1]["judge"] == "Copilot Studio built-in evaluation"
    assert report.last_trend_rows(folder, 10)[-1]["cases"] == "4"
    assert (run / "share" / "report.html").is_file() and (run / "share" / "junit.xml").is_file()

    shared = (run / "share" / "traces" / "builtin-Q1-r1.txt").read_text(encoding="utf-8")
    assert "Answer: (52 characters, not shared)" in shared
    private = (run / "private" / "traces" / "builtin-Q1-r1.txt").read_text(encoding="utf-8")
    assert "Answer: Full-time staff get 20 days of paid leave each year." in private


def test_checks_and_metrics_become_methods_with_builtin_names():
    keyword = {"check": "expect_text_any", "result": "pass", "reason": "Found: leave."}
    invalid = {"name": "Meaning match", "threshold": 0.5, "passed": True, "reason": "Invalid: no answer."}
    invalid["invalid"] = True
    broken = {"name": "Answer quality", "threshold": 1.0, "passed": False, "reason": ""}
    broken["error"] = "No answer."
    labels = {"name": "HR compliance", "threshold": 1, "passed": False}
    labels["reason"] = "Label: Noncompliant (fail)."
    result = {"grades": [keyword], "metrics": [invalid, broken, labels]}
    assert builtin.methods_of(result) == [
        ["AnyKeywordMatch", "Pass", "", "Found: leave."],
        ["CompareMeaning", "Invalid", "50", "Invalid: no answer."],
        ["GeneralQuality", "Error", "100", "No answer."],
        ["HR compliance", "Fail", "100", "Label: Noncompliant (fail)."],
    ]


def test_an_imported_row_fails_or_is_an_error_like_a_csevals_case():
    failed = ["GeneralQuality", "Fail", "", "Seems incomplete"]
    broken = ["ExactMatch", "Error", "", "AgentResponseIsNullOrEmpty"]
    row = {"question": "Hi", "expectedResponse": "", "actualResponse": "", "methods": [failed, broken]}
    result = builtin.imported_result("test", 1, row)
    assert result["status"] == "error"  # the built-in evaluation's own error wins over a fail
    assert result["reason"] == "ExactMatch: AgentResponseIsNullOrEmpty"


def test_short_rows_are_filled_up_to_the_header():
    first = {"question": "Hi", "expectedResponse": "", "actualResponse": "Hello"}
    first["methods"] = [["GeneralQuality", "Pass", "", "Seems relevant"]]
    second = {"question": "Where?", "expectedResponse": "", "actualResponse": "", "methods": []}
    lines = builtin.export_text([first, second]).splitlines()
    assert lines[0] == ",".join(FIRST_COLUMNS)
    assert lines[2] == "Where?,,,,,,"  # 7 cells, like the header


def test_report_options_and_files_are_checked(tmp_path, capsys):
    assert cli.main(["report", str(tmp_path), "--format", "json"]) == 2
    assert cli.main(["report", str(tmp_path), "--import"]) == 2
    printed = capsys.readouterr().out
    assert "--format can only be builtin-csv" in printed
    assert "--import needs a value" in printed

    other = tmp_path / "scores.csv"
    other.write_text("name,score\nA,1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="not a built-in evaluation export"):
        builtin.read_export(other)


FIRST = "How long does a customer have to cancel an online order?"
SECOND = "How soon must a shop refund a cancelled online order?"


def ours(question, repeat, quality, meaning):
    """A made-up csevals result with an Answer quality and a Meaning match metric."""
    metrics = []
    for name, passed in [["Answer quality", quality], ["Meaning match", meaning]]:
        metric = {"name": name, "passed": passed, "threshold": 0.5, "reason": name + " reason"}
        metrics.append(metric)
    return {"question": question, "repeat": repeat, "grades": [], "metrics": metrics}


def theirs(question, methods):
    """A made-up imported built-in result: methods is a list of [type, result]."""
    grades = []
    for method_type, outcome in methods:
        grades.append({"check": method_type, "result": outcome, "reason": "built-in reason"})
    return {"question": question, "repeat": 1, "grades": grades, "metrics": []}


def test_the_verdicts_are_put_side_by_side_method_by_method():
    our_results = [ours(FIRST, 1, True, True), ours(SECOND, 1, True, False), ours(SECOND, 2, False, False)]
    their_results = [
        theirs(FIRST, [["GeneralQuality", "pass"], ["CompareMeaning", "pass"]]),
        theirs(SECOND, [["GeneralQuality", "pass"], ["CompareMeaning", "pass"]]),
        theirs("What is the capital of France?", [["GeneralQuality", "fail"], ["CompareMeaning", "error"]]),
    ]
    found_by_us = builtin.verdicts_of(our_results)
    found_by_builtin = builtin.verdicts_of(their_results)
    text = builtin.parity_text("run-a", "run-b", found_by_us, found_by_builtin)

    assert "2 of the built-in run's 3 questions are in both." in text
    # The second repeat of SECOND is not compared: a case run more than once counts by its first repeat.
    assert "| GeneralQuality | 2 | 2 | 0 |" in text
    assert "| CompareMeaning | 2 | 1 | 1 |" in text
    line = '- CompareMeaning, "' + SECOND + '": csevals Fail (Meaning match reason); '
    assert line + "built-in Pass (built-in reason)" in text


def test_csevals_report_compare_writes_parity_md(monkeypatch, tmp_path, capsys):
    keep_environment(monkeypatch)
    folder = copy_example(tmp_path, "policy")
    assert cli.main(["run", str(folder)]) == 0  # the replay: plain checks only, like the keyword match
    replay = list((folder / "runs").iterdir())[0]
    export = tmp_path / "export.csv"
    # An Evaluation tab export with a keyword match method, for the same two questions.
    header = "question,expectedResponse,actualResponse,"
    header = header + "testMethodType_1,result_1,passingScore_1,explanation_1\n"
    first_row = '"' + FIRST + '",,,AnyKeywordMatch,Pass,,Found 14 days\n'
    second_row = '"' + SECOND + '",,,AnyKeywordMatch,Fail,,No keyword\n'
    export.write_text(header + first_row + second_row, encoding="utf-8")
    assert cli.main(["report", str(folder), "--import", str(export)]) == 0
    imported = []
    for run_folder in (folder / "runs").iterdir():
        if run_folder.name.endswith("-builtin"):
            imported.append(run_folder)
    capsys.readouterr()

    assert cli.main(["report", str(replay), "--compare", str(imported[0])]) == 0
    printed = capsys.readouterr().out
    assert "| AnyKeywordMatch | 2 | 1 | 1 |" in printed
    assert (replay / "share" / "parity.md").read_text(encoding="utf-8").startswith("# Parity: csevals and")
    assert cli.main(["report", str(replay), "--compare", str(tmp_path / "nowhere")]) == 2
