"""csevals run: check a project, run its chosen cases with pytest, then mark flaky repeats, add the results
to history, write the reports and print them. pytest gives each case and repeat its own test, known defects
as strict xfails, and parallel workers (-n). Live runs need --live and CSEVALS_LIVE=1.
"""

import os
import sys
import time
from pathlib import Path

import pytest

from csevals import exit_codes, history, limits, masking, preflight, report, results, selection, validate
from csevals.retention import remove_old_private_folders

CASES_FILE = Path(__file__).resolve().parent / "pytest_cases.py"
USAGE = (
    "Usage: csevals run <project folder> [--replay | --live] [--agent A] [--case C] [--rubric R] [-n WORKERS]"
)
VALUE_OPTIONS = ["--agent", "--case", "--rubric", "-n"]
# The run's own pytest settings, so no other pytest.ini changes how the cases run.
PYTEST_SETTINGS = "[pytest]\nxfail_strict = true\nasyncio_default_fixture_loop_scope = function\n"


def run_command(words):
    """csevals run. Its exit code is one of exit_codes.py's: 0 all passed, 1 a case did not pass, 2 to 5 a
    problem with the setup, a sign-in, the transport or the budget."""
    options, problem = read_options(words)
    if problem != "":
        masking.say(problem)
        print(USAGE)
        return exit_codes.CONFIG
    if options["live"] and os.environ.get("CSEVALS_LIVE") != "1":
        masking.say("live runs need CSEVALS_LIVE=1, because they talk to a real agent and judge")
        return exit_codes.CONFIG

    loaded, problems, summary = validate.load_and_check(options["folder"])
    for problem in problems:
        masking.say(problem)
    if loaded is None:
        return exit_codes.CONFIG
    chosen = selection.selected_cases(loaded, options["agents"], options["cases"], options["rubric"])
    if len(chosen) == 0:
        masking.say("No case matches what was chosen with --agent, --case and --rubric.")
        return exit_codes.CONFIG
    problem = limits.write_cases_problem(loaded, chosen)
    if options["live"] and problem != "":
        masking.say(problem + " Choose fewer cases or repeats.")
        return exit_codes.CONFIG
    if options["live"]:
        # Before the first chat. Only a run without parallel workers has a person to answer a sign-in.
        attended = sys.stdin.isatty() and options["workers"] == ""
        code = preflight.run_preflight(selection.chosen_agents_only(loaded, chosen), attended)
        if code != exit_codes.PASSED:
            return code

    remove_old_private_folders(loaded)
    run = results.new_run(loaded)
    started = time.time()
    code = run_pytest(loaded, run, options)
    run_results = results.read_results(run)
    results.mark_flaky(run, run_results)
    history.add_results(loaded["folder"], run_results)
    manifest = report.make_manifest(loaded, run, options, started, time.time() - started)
    results.write_json(run["share"] / "run.json", manifest)
    history.add_trend_row(loaded["folder"], report.trend_row(manifest, run_results))
    print_results(run, run_results, report.write_reports(loaded["folder"], run))
    return exit_codes.run_code(run_results, code)


def read_options(words):
    """The folder and the options of csevals run. Gives back (the options, a problem or "")."""
    options = {"folder": "", "live": False, "agents": [], "cases": [], "rubric": "", "workers": ""}
    index = 0
    while index < len(words):
        word = words[index]
        if word in VALUE_OPTIONS:
            if index + 1 == len(words):
                return options, word + " needs a value"
            add_value(options, word, words[index + 1])
            index = index + 1
        elif word == "--live" or word == "--replay":
            options["live"] = word == "--live"
        elif word.startswith("-"):
            return options, "Unknown option: " + word
        else:
            options["folder"] = word
        index = index + 1
    if options["folder"] == "":
        return options, "Which project? Give its folder."
    return options, ""


def add_value(options, option, value):
    """Keep the value of --agent or --case (both can be given more than once), --rubric or -n."""
    if option == "--agent":
        options["agents"].append(value)
    elif option == "--case":
        options["cases"].append(value)
    elif option == "--rubric":
        options["rubric"] = value
    else:
        options["workers"] = value


def run_pytest(loaded, run, options):
    """Run pytest on pytest_cases.py. The run and choices reach it, and its workers, by the environment."""
    os.environ["CSEVALS_PROJECT"] = str(loaded["folder"])
    os.environ["CSEVALS_RUN_ID"] = run["id"]
    os.environ["CSEVALS_AGENTS"] = ";".join(options["agents"])
    os.environ["CSEVALS_CASES"] = ";".join(options["cases"])
    os.environ["CSEVALS_RUBRIC"] = options["rubric"]
    os.environ["CSEVALS_MODE"] = "replay"
    if options["live"]:
        os.environ["CSEVALS_MODE"] = "live"
    settings_file = run["private"] / "pytest.ini"
    settings_file.parent.mkdir(parents=True, exist_ok=True)
    settings_file.write_text(PYTEST_SETTINGS, encoding="utf-8")

    words = [str(CASES_FILE), "-c", str(settings_file), "--rootdir", str(run["private"])]
    # pytest's own temporary folders go into the run too, not into the computer's temp folder.
    words = words + ["--basetemp", str(run["private"] / "pytest-temp")]
    # -q, -rN and --tb=no keep pytest's own report short: the lines printed after it tell what happened.
    words = words + ["-p", "no:deepeval", "-p", "no:cacheprovider", "-q", "-rN", "--tb=no"]
    workers = limits.workers_allowed(loaded["settings"].get("limits", {}), options["workers"])
    if workers != "":
        words = words + ["-n", workers]
    return int(pytest.main(words))


def print_results(run, run_results, summary):
    """One line per case result, then the run's summary and where its reports are."""
    for result in run_results:
        masking.say(result_line(result))
    if len(run_results) == 0:
        masking.say("No case finished (see pytest's message above).")
    masking.say("")
    masking.say(summary.strip())
    masking.say("")
    masking.say("Reports: runs/" + run["id"] + "/share (summary.md, report.html, junit.xml)")


def result_line(result):
    """One line for a case result, like: FAIL  quiz-S3-r1  no_card_after: Expected ...  [likely defect]"""
    name = results.case_name(result["agent"], result["case_id"], result["repeat"])
    line = result["status"].upper().ljust(5) + " " + name
    if result["reason"] != "":
        # The reason on one line, cut to 200 characters.
        line = line + "  " + " ".join(result["reason"].split())[:200]
    if result["likely_defect"]:
        line = line + "  [likely defect]"
    elif result["needs_review"]:
        line = line + "  [needs review]"
    if result.get("flaky"):
        line = line + "  [flaky]"
    return line
