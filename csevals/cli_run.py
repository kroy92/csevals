"""csevals run: check a project, choose its cases, run each case and repeat (runner.py), then mark flaky
repeats, add the results to history, write the reports and print the summary. Live runs need --live and
CSEVALS_LIVE=1.

Without -n the cases run one after another in this process. With -n 3, three worker processes run them (each
like a small csevals of its own, started by Python's concurrent.futures) and all write into the same run.
Agents allow only a few messages a minute, so most projects run one chat at a time.
"""

import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

from csevals import (
    checks_custom,
    exit_codes,
    journey_steps,
    masking,
    preflight,
    project,
    report,
    results,
    settings,
    validate,
)
from csevals.project import text_in

USAGE = (
    "Usage: csevals run <project folder> [--replay | --live] [--agent A] [--case C] [--rubric R] [-n WORKERS]"
)
VALUE_OPTIONS = ["--agent", "--case", "--rubric", "-n"]
# What this process needs to run cases (start_worker sets it up): the project, the run, how many workers share
# the run, and each agent's custom checks.
WORKER = {}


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

    # Step 1: check the project and choose the cases.
    loaded, problems, summary = validate.load_and_check(options["folder"])
    for problem in problems:
        masking.say(problem)
    if loaded is None:
        return exit_codes.CONFIG
    chosen = selected_cases(loaded, options["agents"], options["cases"], options["rubric"])
    if len(chosen) == 0:
        masking.say("No case matches what was chosen with --agent, --case and --rubric.")
        return exit_codes.CONFIG
    problem = write_cases_problem(loaded, chosen)
    if options["live"] and problem != "":
        masking.say(problem + " Choose fewer cases or repeats.")
        return exit_codes.CONFIG
    workers = workers_allowed(loaded["settings"].get("limits", {}), options["workers"])

    # Step 2: before a live run's first chat, the preflight. Only one worker has a person to answer a sign-in.
    if options["live"]:
        attended = sys.stdin.isatty() and workers == 1
        code = preflight.run_preflight(chosen_agents_only(loaded, chosen), attended)
        if code != exit_codes.PASSED:
            return code

    # Step 3: run the cases. After Ctrl+C the cases that finished keep their results, for the reports.
    results.remove_old_private_folders(loaded)
    run = results.new_run(loaded)
    run["live"] = options["live"]
    started = time.time()
    stopped = False
    try:
        run_cases(loaded, run, chosen, workers)
    except KeyboardInterrupt:
        masking.say("Stopped with Ctrl+C. The reports show the cases that finished.")
        stopped = True

    # Step 4: flaky repeats, history, the run's manifest and trend row, then the reports.
    run_results = results.read_results(run)
    results.mark_flaky(run, run_results)
    report.add_results(loaded["folder"], run_results)
    manifest = report.make_manifest(loaded, run, options, started, time.time() - started)
    results.write_json(run["share"] / "run.json", manifest)
    report.add_trend_row(loaded["folder"], report.trend_row(manifest, run_results))
    print_summary(run, run_results, report.write_reports(loaded["folder"], run))
    return exit_codes.run_code(run_results, stopped)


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
    if options["workers"] not in ["", "auto"] and not options["workers"].isdigit():
        return options, "-n needs a number of workers, or auto"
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


def selected_cases(loaded, agents, case_ids, rubric):
    """One item per chosen case and repeat: its agent, its values, the repeat and a name like quiz-S1-r2.
    A case is chosen when it is enabled and matches --agent, --case and --rubric (when they are given)."""
    items = []
    for name in loaded["agents"]:
        if len(agents) > 0 and name not in agents:
            continue
        agent = loaded["agents"][name]
        for case_file in agent["case_files"]:
            for row in case_file["rows"]:
                case = row["values"]
                if text_in(case, "enabled") == "no":
                    continue
                if len(case_ids) > 0 and text_in(case, "case_id") not in case_ids:
                    continue
                if rubric != "" and text_in(case, "rubric") != rubric:
                    continue
                # Each repeat of a case: its repeats column, else the agent's default, else 1.
                repeats = text_in(case, "repeats")
                if repeats == "":
                    repeats = str(agent["settings"].get("defaults", {}).get("repeats", 1))
                for repeat in range(1, int(repeats) + 1):
                    item = {"agent": name, "case": case, "repeat": repeat}
                    item["name"] = results.case_name(name, text_in(case, "case_id"), repeat)
                    items.append(item)
    return items


def chosen_agents_only(loaded, chosen):
    """The project with only the agents of the chosen cases, so a live run's preflight checks what the run
    uses: an agent that isn't set up yet can't stop a run of the others."""
    narrowed = dict(loaded)
    narrowed["agents"] = {}
    for item in chosen:
        narrowed["agents"][item["agent"]] = loaded["agents"][item["agent"]]
    return narrowed


def write_cases_problem(loaded, chosen):
    """A problem when more chosen chats write data than [limits] max_write_cases_per_run allows, else ""."""
    most = loaded["settings"].get("limits", {}).get("max_write_cases_per_run")
    if most is None:
        return ""
    count = 0
    for item in chosen:
        if writes(loaded["agents"][item["agent"]], item["case"]):
            count = count + 1
    if count <= most:
        return ""
    found = str(count) + " chats that write data"
    return "These choices make " + found + ", more than [limits] max_write_cases_per_run = " + str(most) + "."


def writes(agent, case):
    """True when a case writes data: its writes column says yes, or its journey says what it writes."""
    if text_in(case, "writes") == "yes":
        return True
    name = text_in(case, "journey")
    if name == "" and text_in(case, "message") == "":
        name = agent["settings"].get("defaults", {}).get("journey", "")
    return name in agent["journeys"] and "writes" in agent["journeys"][name]


def workers_allowed(limits, workers):
    """How many workers a run uses: -n's number, at most [limits] max_parallel_chats, and 1 without -n.
    -n auto means max_parallel_chats, or one worker per processor when the project sets no limit."""
    most = limits.get("max_parallel_chats")
    count = 1
    if workers == "auto" and most:
        count = most
    elif workers == "auto":
        count = os.cpu_count()
    elif workers != "":
        count = int(workers)
    if most and count > most:
        count = most
    if count < 1:
        count = 1
    return count


def run_cases(loaded, run, chosen, workers):
    """Run every chosen case and repeat, and print a line as each one finishes."""
    setup = [str(loaded["folder"]), run["id"], run["live"], workers]
    if workers == 1:
        start_worker(setup[0], setup[1], setup[2], setup[3])
        for item in chosen:
            masking.say(result_line(run_one(item)))
        return
    pool = ProcessPoolExecutor(max_workers=workers, initializer=start_worker, initargs=setup)
    try:
        waiting = []
        for item in chosen:
            waiting.append(pool.submit(run_one, item))
        for done in as_completed(waiting):
            masking.say(result_line(done.result()))
    finally:
        # After Ctrl+C the cases that have not started yet are dropped.
        pool.shutdown(cancel_futures=True)


def start_worker(folder, run_id, live, workers):
    """Set up this process to run cases: the project and run, DeepEval made quiet, and this worker's share of
    the token budget and of the messages a minute."""
    loaded = project.load_project(folder)
    run = results.run_from(loaded, run_id)
    run["live"] = live
    settings.quiet_deepeval(run["private"])
    from csevals import judges  # judges imports DeepEval, so only now that DeepEval is quiet

    judge = loaded["settings"].get("judge", {})
    judges.start_ledger(judge.get("max_tokens_per_run"), run["private"] / "judge_calls", workers)
    journey_steps.start_pacing(loaded["settings"].get("limits", {}), workers)
    # How long DeepEval gives one metric on one chat. Its own limit (about 3 minutes) is too short for a judge
    # that thinks hard about a long chat; the proof of concept used 1200 seconds.
    if judge.get("metric_timeout_s") is not None:
        os.environ["DEEPEVAL_PER_TASK_TIMEOUT_SECONDS_OVERRIDE"] = str(judge["metric_timeout_s"])
    for name in loaded["agents"]:
        masking.hide_names(loaded["agents"][name])
    WORKER["project"] = loaded
    WORKER["run"] = run
    WORKER["workers"] = workers
    WORKER["custom"] = {}


def run_one(item):
    """Run one repeat of a case in this worker, and give back its result."""
    from csevals import judges, runner  # both import DeepEval: start_worker made it quiet first

    agent = WORKER["project"]["agents"][item["agent"]]
    if agent["name"] not in WORKER["custom"]:
        WORKER["custom"][agent["name"]] = checks_custom.load_custom_checks(agent["folder"])
    # A live chat is scored by the project's judge, a new one for each case as in the proof of concept: its
    # async parts belong to one event loop, and each case is scored in a new one (the chat's asyncio.run
    # calls end the last). A replay uses the scores saved with its recording.
    judge = None
    if WORKER["run"]["live"]:
        judge = judges.make_judge(WORKER["project"]["settings"], WORKER["workers"])
    custom = WORKER["custom"][agent["name"]]
    return runner.run_case(WORKER["run"], agent, item["case"], judge, custom, item["repeat"])


def print_summary(run, run_results, summary):
    """The flaky cases, the run's summary and where its reports are."""
    flaky = []
    for result in run_results:
        if result["flaky"]:
            flaky.append(results.case_name(result["agent"], result["case_id"], result["repeat"]))
    if len(flaky) > 0:
        masking.say("Flaky (some repeats passed and some failed): " + ", ".join(flaky))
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
    return line
