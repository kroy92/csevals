"""Results: a run's folders, one record per case (PLAN.md section 5.8), and the files saved for each case.

runs/<id>/share/ is for everyone who reads the report: results and traces, masked, and without the agent's
words when the project's [privacy] share_chat_text is false. runs/<id>/private/ keeps the whole chat and trace
(masked too), the judge calls and DeepEval's files. A case's files (like its transcript) are named by path and
sha256 only. A run's private folder is kept only for project.toml [privacy] keep_private_days days; its share
folder, with the reports and results, and the history stay.
"""

import copy
import hashlib
import json
import shutil
import time
from pathlib import Path

from csevals import masking, timeline
from csevals.validate import how_many
from csevals.validate_cases import text_in


def new_run(project):
    """A new run, named by the time and the project folder's name, like 20261223-101500-quiz."""
    return run_from(project, time.strftime("%Y%m%d-%H%M%S") + "-" + Path(project["folder"]).name)


def run_from(project, run_id):
    """The run with this id: its folders, whether chat text may be shared, and whether its chats are live."""
    run = run_at(Path(project["folder"]) / "runs" / run_id)
    run["share_chat_text"] = project["settings"].get("privacy", {}).get("share_chat_text", False)
    run["project_folder"] = Path(project["folder"])
    run["live"] = False  # csevals run --live makes it True
    return run


def run_at(folder):
    """The run kept in this folder: its id (the folder's name) and its share and private folders."""
    return {"id": folder.name, "folder": folder, "share": folder / "share", "private": folder / "private"}


def read_results(run):
    """Every result record of a run, in name order (quiz-S1-r1, quiz-S1-r2, quiz-S2-r1, ...)."""
    found = []
    folder = run["share"] / "results"
    if folder.is_dir():
        for path in sorted(folder.glob("*.json")):
            found.append(json.loads(path.read_text(encoding="utf-8")))
    return found


def mark_flaky(run, run_results):
    """Repeats of a case that passed some times and failed at others are flaky: say so in their records."""
    statuses = {}
    for result in run_results:
        key = result["agent"] + "-" + result["case_id"]
        if key not in statuses:
            statuses[key] = []
        statuses[key].append(result["status"])
    for result in run_results:
        found = statuses[result["agent"] + "-" + result["case_id"]]
        result["flaky"] = is_flaky(found)
        name = case_name(result["agent"], result["case_id"], result["repeat"])
        write_json(run["share"] / "results" / (name + ".json"), result)


def is_flaky(statuses):
    """True when some repeats passed and some failed. Errors don't count: they are not the agent's doing."""
    passed = "pass" in statuses or "xpass" in statuses
    failed = "fail" in statuses or "xfail" in statuses
    return passed and failed


def case_name(agent_name, case_id, repeat):
    """The name of a case's files, like quiz-S3-r1."""
    return agent_name + "-" + case_id + "-r" + str(repeat)


def file_refs(case, agent):
    """Each file the case names (like its transcript): its path and sha256, never its text."""
    refs = []
    columns = agent["settings"].get("case_files", {})
    for name in columns:
        path = text_in(case, columns[name])
        if path != "":
            data = (Path(agent["folder"]) / path).read_bytes()
            refs.append({"file": path, "sha256": hashlib.sha256(data).hexdigest()})
    return refs


def timing_of(trace, chat_seconds, judge_seconds):
    """How long the chat and the scoring took, the exchanges and messages, and the slowest measured turn."""
    messages = 0
    slowest = None
    for turn in trace["turns"]:
        messages = messages + len(turn["messages"])
        if turn["latency_ms"] is None:
            continue
        if slowest is None or turn["latency_ms"] > slowest:
            slowest = turn["latency_ms"]
    timing = {"chat_s": round(chat_seconds, 1), "judge_s": round(judge_seconds, 1)}
    timing["exchanges"] = len(trace["turns"]) - 1
    timing["messages"] = messages
    timing["slowest_turn_ms"] = slowest
    return timing


def without_agent_words(trace):
    """A copy of a trace for share/, when chat text may not be shared: the agent's message texts left out."""
    shared = copy.deepcopy(trace)
    for turn in shared["turns"]:
        for message in turn["messages"]:
            if message["text"] != "":
                message["text"] = "(" + str(len(message["text"])) + " characters, not shared)"
    return shared


def save_case(run, result, turns, case_trace):
    """Save a case: its result and trace in share/, its whole chat and trace in private/ (all masked)."""
    name = case_name(result["agent"], result["case_id"], result["repeat"])
    shared_trace = case_trace
    if not run["share_chat_text"]:
        shared_trace = without_agent_words(case_trace)
    write_json(run["share"] / "results" / (name + ".json"), result)
    write_json(run["share"] / "traces" / (name + ".json"), shared_trace)
    write_text(run["share"] / "traces" / (name + ".txt"), timeline.timeline_text(shared_trace))
    write_json(run["private"] / "traces" / (name + ".json"), case_trace)
    write_json(run["private"] / "chats" / (name + ".json"), {"turns": turns})


def write_json(path, data):
    """Write data as JSON, masked, making its folder first."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(masking.mask_data(data), indent=2, ensure_ascii=False), encoding="utf-8")


def write_text(path, text):
    """Write text, masked, making its folder first."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(masking.mask_text(text), encoding="utf-8")


def remove_old_private_folders(project):
    """Delete the private folder of every run older than keep_private_days, and say how many went."""
    days = project["settings"].get("privacy", {}).get("keep_private_days")
    runs_folder = Path(project["folder"]) / "runs"
    if days is None or not runs_folder.is_dir():
        return
    # A run's id starts with the time it started, like 20261223-101500, so ids compare like times.
    oldest = time.strftime("%Y%m%d-%H%M%S", time.localtime(time.time() - days * 24 * 60 * 60))
    count = 0
    for run_folder in sorted(runs_folder.iterdir()):
        private = run_folder / "private"
        if run_folder.name < oldest and private.is_dir():
            shutil.rmtree(private)
            count = count + 1
    if count > 0:
        message = "Deleted the private folders of " + how_many(count, "run") + " older than " + str(days)
        masking.say(message + " days (project.toml [privacy] keep_private_days).")
