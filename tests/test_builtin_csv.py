"""The built-in evaluation's CSV: a run exported in its columns, and an export read back into a run, its
reports and the trend. fixtures/builtin_export.csv is made up, in the columns Copilot Studio exports."""

import csv
from pathlib import Path

import pytest
from run_helpers import copy_example, keep_environment

from csevals import builtin_csv, builtin_import, cli, history, masking, results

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
    assert masking.find_unmasked((run / "share" / "builtin.csv").read_text(encoding="utf-8")) == []


def test_an_export_reads_back_with_the_same_verdicts(tmp_path, monkeypatch):
    folder, run = replay_and_export(tmp_path, monkeypatch)
    rows = builtin_import.read_export(run / "share" / "builtin.csv")
    statuses = []
    for number in range(len(rows)):
        statuses.append(builtin_import.imported_result("test", number + 1, rows[number])["status"])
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
    assert history.last_trend_rows(folder, 10)[-1]["judge"] == "Copilot Studio built-in evaluation"
    assert history.last_trend_rows(folder, 10)[-1]["cases"] == "4"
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
    assert builtin_csv.methods_of(result) == [
        ["AnyKeywordMatch", "Pass", "", "Found: leave."],
        ["CompareMeaning", "Invalid", "50", "Invalid: no answer."],
        ["GeneralQuality", "Error", "100", "No answer."],
        ["HR compliance", "Fail", "100", "Label: Noncompliant (fail)."],
    ]


def test_an_imported_row_fails_or_is_an_error_like_a_csevals_case():
    failed = ["GeneralQuality", "Fail", "", "Seems incomplete"]
    broken = ["ExactMatch", "Error", "", "AgentResponseIsNullOrEmpty"]
    row = {"question": "Hi", "expectedResponse": "", "actualResponse": "", "methods": [failed, broken]}
    result = builtin_import.imported_result("test", 1, row)
    assert result["status"] == "error"  # the built-in evaluation's own error wins over a fail
    assert result["reason"] == "ExactMatch: AgentResponseIsNullOrEmpty"


def test_short_rows_are_filled_up_to_the_header():
    first = {"question": "Hi", "expectedResponse": "", "actualResponse": "Hello"}
    first["methods"] = [["GeneralQuality", "Pass", "", "Seems relevant"]]
    second = {"question": "Where?", "expectedResponse": "", "actualResponse": "", "methods": []}
    lines = builtin_csv.export_text([first, second]).splitlines()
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
        builtin_import.read_export(other)
