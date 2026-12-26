"""Reports: summary.md, report.html, junit.xml and trend.csv after a replay of the quiz example. No calls."""

import html
import xml.etree.ElementTree as ElementTree

from run_helpers import copy_example, find_unmasked, keep_environment, run_results, set_column

from csevals import cli, masking, report, report_html, report_summary

REPORTS = ["summary.md", "report.html", "junit.xml"]


def replay(folder, capsys):
    """csevals run on a copy of the quiz example. Gives back the run's share folder and what was printed."""
    cli.main(["run", str(folder), "--replay", "--rubric", "R1 Quiz flow"])  # the three quiz sessions
    printed = capsys.readouterr().out
    runs = list((folder / "runs").iterdir())
    return runs[0] / "share", printed


def long_transcript_lines(folder):
    """The transcript lines longer than 80 characters. A judge may quote a few words, never a whole line."""
    found = []
    for path in (folder / "agents" / "quiz" / "data" / "transcripts").glob("*.txt"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if len(line.strip()) > 80:
                found.append(line.strip())
    return found


def test_a_run_writes_its_reports(tmp_path, monkeypatch, capsys):
    keep_environment(monkeypatch)
    folder = copy_example(tmp_path)
    share, printed = replay(folder, capsys)

    summary = (share / "summary.md").read_text(encoding="utf-8")
    assert "PASS 1 · FAIL 2 · ERROR 0" in summary
    assert "- quiz-S3-r1 (fail): no_card_after:" in summary
    assert "acknowledged option A even though the learner" in summary  # the judge's words around the phrase
    assert "## What failed and why" in printed
    assert "Reports: runs/" + share.parent.name + "/share" in printed

    suites = ElementTree.parse(share / "junit.xml").getroot()
    assert suites.get("tests") == "3" and suites.get("failures") == "2"
    s3 = suites.find("testsuite/testcase[@name='S3-r1']")
    assert s3.find("failure").get("type") == "check failed"
    assert s3.find("properties/property[@name='score: Tool use']").get("value") == "1.0"

    trend = report.last_trend_rows(folder, 10)
    assert len(trend) == 1
    assert trend[0]["cases"] == "3" and trend[0]["pass"] == "1" and trend[0]["pass_rate"] == "0.33"


def test_shared_reports_hide_ids_escape_html_and_leave_out_transcripts(tmp_path, monkeypatch, capsys):
    keep_environment(monkeypatch)
    folder = copy_example(tmp_path)
    share, printed = replay(folder, capsys)

    page = (share / "report.html").read_text(encoding="utf-8")
    assert "Leadership &amp; Culture" in page and "Leadership & Culture" not in page
    long_lines = long_transcript_lines(folder)
    assert len(long_lines) > 30
    for name in REPORTS:
        text = html.unescape((share / name).read_text(encoding="utf-8"))
        assert find_unmasked(text) == []
        for line in long_lines:
            assert line not in text, name + " has a line of a transcript"


def test_report_writes_the_newest_run_again(tmp_path, monkeypatch, capsys):
    keep_environment(monkeypatch)
    folder = copy_example(tmp_path)
    set_column(folder, "known_defect", {"S3": "19 Nov: the quiz starts again after the result"})
    share, printed = replay(folder, capsys)
    assert run_results(folder)["quiz-S3-r1"]["status"] == "xfail"
    (folder / "runs" / "20000101-000000-quiz").mkdir()  # an older run: runs/latest must not pick it
    for name in REPORTS:
        (share / name).unlink()

    assert cli.main(["report", str(folder / "runs" / "latest")]) == 0
    assert "Reports: runs/" + share.parent.name + "/share" in capsys.readouterr().out
    for name in REPORTS:
        assert (share / name).is_file()
    suites = ElementTree.parse(share / "junit.xml").getroot()
    assert suites.get("skipped") == "1" and suites.get("failures") == "1"
    assert "- quiz-S3-r1 (" not in (share / "summary.md").read_text(encoding="utf-8")  # it failed as expected
    trend = report.last_trend_rows(folder, 10)
    assert len(trend) == 1  # report adds no second row for the same run
    assert trend[0]["pass_rate"] == "0.67"  # S2 passed and S3 failed as expected: 2 of 3


def test_report_needs_a_finished_run(tmp_path, capsys):
    assert cli.main(["report"]) == 2
    assert cli.main(["report", str(tmp_path / "runs" / "latest")]) == 2
    assert "No finished run at" in capsys.readouterr().out


def made_up_result(case_id, status):
    """A result record with just the fields report.junit_xml reads."""
    result = {"agent": "quiz", "case_id": case_id, "repeat": 1, "status": status}
    result["exit_reason"] = "setup error"
    result["reason"] = "No recording for this case."
    result["known_defect"] = "made up"
    result["timing"] = {"chat_s": 2.0, "judge_s": 0.5}
    result["needs_review"] = False
    result["likely_defect"] = False
    result["severity"] = "normal"
    result["transport"] = "replay"
    result["trace"] = "traces/quiz-" + case_id + "-r1.txt"
    result["metrics"] = []
    return result


def test_junit_shows_each_status_its_own_way():
    records = []
    statuses = ["pass", "fail", "error", "xfail", "xpass"]
    for number in range(5):
        records.append(made_up_result("S" + str(number + 1), statuses[number]))
    suites = ElementTree.fromstring(report.junit_xml("test", records))

    counts = [suites.get("tests"), suites.get("failures"), suites.get("errors"), suites.get("skipped")]
    assert counts == ["5", "2", "1", "1"]
    tests = suites.findall("testsuite/testcase")
    assert tests[0].get("time") == "2.5"
    assert len(tests[0]) == 1  # a pass has only its properties
    assert tests[1].find("failure").text == "No recording for this case."
    assert tests[2].find("error").get("type") == "setup error"
    assert tests[3].find("skipped").get("message") == "known defect: made up"
    assert tests[4].find("failure").get("type") == "xpass"


def test_html_text_is_masked_first_then_escaped():
    masking.start_fresh()
    cells = report_html.table(["Said"], [["3f2504e0-4f89-11d3-9a0c-0305e82c3301 <b>hi</b> & bye"], [None]])
    assert "<td>&lt;id-1&gt; &lt;b&gt;hi&lt;/b&gt; &amp; bye</td>" in cells
    assert "<td></td>" in cells  # nothing to show is an empty cell, not "None"


def test_long_text_is_cut_and_the_critical_phrase_is_quoted():
    assert report_summary.one_line("one\n two   three", 7) == "one two..."
    assert report_summary.one_line("short", 400) == "short"
    reason = "x" * 300 + " it moved on even though the learner did not answer " + "y" * 300
    metric = {"triage": "likely defect: 'even though'", "critical_phrase": "even though", "reason": reason}
    quoted = report_summary.excerpt(metric)
    assert "it moved on even though the learner" in quoted
    assert len(quoted) < 250
