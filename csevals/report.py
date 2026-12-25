"""A run's reports in share/: summary.md (also the pipeline's run summary), report.html and junit.xml.

csevals run writes them at the end of a run; csevals report <run folder> writes them again from its results.
"""

import json
import time

from csevals import __version__, history, junit, report_html, results
from csevals.report_summary import counts_line, counts_of, header_line, judges_of, summary_text


def write_reports(project_folder, run):
    """Write summary.md, report.html and junit.xml into the run's share folder. Gives back the summary."""
    run_results = results.read_results(run)
    manifest = read_manifest(run)
    trend = history.last_trend_rows(project_folder, 10)
    summary = summary_text(manifest, run_results, trend[-5:])
    results.write_text(run["share"] / "summary.md", summary)
    title = "EVALS " + manifest["run_id"]
    header = [header_line(manifest, run_results), counts_line(run_results)]
    html_page = report_html.page(title, header, run_results, read_traces(run, run_results), trend)
    (run["share"] / "report.html").write_text(html_page, encoding="utf-8")
    junit_text = junit.junit_xml(manifest["run_id"], run_results)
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
    row["judge_cost"] = ""  # needs judge prices (PLAN.md open question 7)
    row["estimated_credits"] = ""
    row["minutes"] = manifest["minutes"]
    return row
