"""The parity report (builtin.py): csevals' verdicts next to the built-in evaluation's, method by method."""

from run_helpers import copy_example, keep_environment

from csevals import builtin, cli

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
