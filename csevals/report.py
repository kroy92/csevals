"""A run's reports in share/: summary.md (also the pipeline's run summary), report.html and junit.xml, and the
project's history: every case result in history/results.jsonl and one row per run in history/trend.csv.

csevals run writes them at the end of a run; csevals report <run folder> writes them again from its results.
junit.xml is for the Azure Pipelines Tests tab: one test per case and repeat, with its scores as properties.
pass shows as passed, fail and xpass as failed, error as an error, and xfail (a known defect) as skipped.
"""

import csv
import json
import time
import xml.etree.ElementTree as ElementTree
from pathlib import Path

from csevals import __version__, masking, report_html, results
from csevals.report_summary import counts_line, counts_of, header_line, judges_of, summary_text

TREND_COLUMNS = ["run_id", "date", "project", "agents", "judge", "workers", "cases", "pass", "fail", "xfail"]
TREND_COLUMNS = TREND_COLUMNS + ["xpass", "flaky", "errors", "needs_review", "pass_rate", "judge_tokens"]
TREND_COLUMNS = TREND_COLUMNS + ["judge_cost", "estimated_credits", "minutes"]


def write_reports(project_folder, run):
    """Write summary.md, report.html and junit.xml into the run's share folder. Gives back the summary."""
    run_results = results.read_results(run)
    manifest = read_manifest(run)
    trend = last_trend_rows(project_folder, 10)
    summary = summary_text(manifest, run_results, trend[-5:])
    results.write_text(run["share"] / "summary.md", summary)
    title = "EVALS " + manifest["run_id"]
    header = [header_line(manifest, run_results), counts_line(run_results)]
    html_page = report_html.page(title, header, run_results, read_traces(run, run_results), trend)
    (run["share"] / "report.html").write_text(html_page, encoding="utf-8")
    junit_text = junit_xml(manifest["run_id"], run_results)
    (run["share"] / "junit.xml").write_text(junit_text, encoding="utf-8")
    return summary


def make_manifest(loaded, run, options, started, seconds):
    """What a run was: project, agents, mode, workers, choices, when it started and how long it took."""
    agents = options["agents"]
    if len(agents) == 0:
        agents = list(loaded["agents"])
    workers = options["workers"]
    if workers == "":
        workers = "1"
    manifest = {"run_id": run["id"], "framework_version": __version__}
    manifest["project"] = loaded["settings"].get("name")
    manifest["agents"] = agents
    manifest["mode"] = "replay"
    if options["live"]:
        manifest["mode"] = "live"
    manifest["workers"] = workers
    choices = {"agents": options["agents"], "cases": options["cases"], "rubric": options["rubric"]}
    manifest["choices"] = choices
    manifest["started"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(started))
    manifest["minutes"] = round(seconds / 60, 1)
    return manifest


def read_manifest(run):
    """What csevals run saved about the run (share/run.json)."""
    return json.loads((run["share"] / "run.json").read_text(encoding="utf-8"))


def read_traces(run, run_results):
    """Each case's shared trace, by name, like {"quiz-S1-r1": {...}}."""
    traces = {}
    for result in run_results:
        name = results.case_name(result["agent"], result["case_id"], result["repeat"])
        path = run["share"] / "traces" / (name + ".json")
        if path.is_file():
            traces[name] = json.loads(path.read_text(encoding="utf-8"))
    return traces


def trend_row(manifest, run_results):
    """One row of history/trend.csv for a run."""
    counts = counts_of(run_results)
    row = {"run_id": manifest["run_id"], "date": manifest["started"], "project": manifest["project"]}
    row["agents"] = ";".join(manifest["agents"])
    row["judge"] = judges_of(run_results)
    row["workers"] = manifest["workers"]
    for name in ["cases", "pass", "fail", "xfail", "xpass", "flaky"]:
        row[name] = counts[name]
    row["errors"] = counts["error"]
    row["needs_review"] = counts["review"]
    row["pass_rate"] = ""
    if counts["cases"] > 0:
        row["pass_rate"] = round((counts["pass"] + counts["xfail"]) / counts["cases"], 2)
    row["judge_tokens"] = counts["tokens"]
    row["judge_cost"] = ""  # needs the judges' prices, which csevals does not know
    row["estimated_credits"] = ""
    row["minutes"] = manifest["minutes"]
    return row


def add_results(project_folder, run_results):
    """Add a run's results to history/results.jsonl, one masked line per case result."""
    path = Path(project_folder) / "history" / "results.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    # "a" adds to the end of the file, so earlier runs stay in it.
    with open(path, "a", encoding="utf-8") as file:
        for result in run_results:
            file.write(json.dumps(masking.mask_data(result), ensure_ascii=False) + "\n")
    return path


def add_trend_row(project_folder, row):
    """Add one run's row to history/trend.csv, with the column names first when the file is new."""
    path = Path(project_folder) / "history" / "trend.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    is_new = not path.is_file()
    with open(path, "a", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=TREND_COLUMNS)
        if is_new:
            writer.writeheader()
        writer.writerow(row)


def last_trend_rows(project_folder, count):
    """The last count rows of history/trend.csv, oldest first. None yet gives an empty list."""
    path = Path(project_folder) / "history" / "trend.csv"
    if not path.is_file():
        return []
    with open(path, encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    return rows[-count:]


def junit_xml(run_id, run_results):
    """The run's results as JUnit XML text, masked. ElementTree escapes the special characters."""
    suites = ElementTree.Element("testsuites", {"name": "csevals " + run_id})
    suite_of = {}
    for result in run_results:
        if result["agent"] not in suite_of:
            suite_of[result["agent"]] = ElementTree.SubElement(suites, "testsuite", {"name": result["agent"]})
        seconds = result["timing"]["chat_s"] + result["timing"]["judge_s"]
        name = result["case_id"] + "-r" + str(result["repeat"])
        attributes = {"classname": result["agent"], "name": name, "time": str(round(seconds, 1))}
        test = ElementTree.SubElement(suite_of[result["agent"]], "testcase", attributes)
        add_properties(test, result)
        add_outcome(test, result)
    count_tests(suites)
    for suite in suites:
        count_tests(suite)
    return ElementTree.tostring(suites, encoding="unicode")


def add_properties(test, result):
    """Properties the Tests tab shows for a test: its status, its triage, its scores and its trace."""
    found = ElementTree.SubElement(test, "properties")
    values = [["status", result["status"]], ["needs_review", result["needs_review"]]]
    values = values + [["likely_defect", result["likely_defect"]], ["severity", result["severity"]]]
    values = values + [["flaky", result.get("flaky", False)], ["transport", result["transport"]]]
    values = values + [["trace", result["trace"]]]
    for metric in result["metrics"]:
        score = metric["score"]
        if metric.get("invalid"):
            score = "invalid"
        values.append(["score: " + metric["name"], score])
    for name, value in values:
        ElementTree.SubElement(found, "property", {"name": name, "value": masking.mask_text(str(value))})


def add_outcome(test, result):
    """A failure, an error or a skip under the test, by the case's status. A passed test has none."""
    reason = masking.mask_text(result["reason"])
    known = masking.mask_text(result["known_defect"])
    # The Tests tab shows the message in its list, so it is kept short; the full reason is the element's text.
    attributes = {"message": reason[:300], "type": result["exit_reason"]}
    if result["status"] == "fail":
        failure = ElementTree.SubElement(test, "failure", attributes)
        failure.text = reason
    elif result["status"] == "xpass":
        message = "The known defect did not show, so it may be fixed: " + known
        ElementTree.SubElement(test, "failure", {"message": message, "type": "xpass"})
    elif result["status"] == "error":
        error = ElementTree.SubElement(test, "error", attributes)
        error.text = reason
    elif result["status"] == "xfail":
        ElementTree.SubElement(test, "skipped", {"message": "known defect: " + known})


def count_tests(element):
    """Write the numbers of tests, failures, errors and skips on a testsuites or testsuite element."""
    counts = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for test in element.iter("testcase"):
        counts["tests"] = counts["tests"] + 1
        if test.find("failure") is not None:
            counts["failures"] = counts["failures"] + 1
        if test.find("error") is not None:
            counts["errors"] = counts["errors"] + 1
        if test.find("skipped") is not None:
            counts["skipped"] = counts["skipped"] + 1
    for name in counts:
        element.set(name, str(counts[name]))
