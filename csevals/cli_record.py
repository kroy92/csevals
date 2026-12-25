"""csevals record: chat once with the real agent and save the chat, to see what the agent really sends
before writing a case's checks.

What is sent is one message (--message) or a case from the agent's cases files (--case). The chat is saved,
masked, as agents/<agent>/recordings/<case id>.json, which csevals run --replay plays back for that case, and
a draft row for a cases file is added to agents/<agent>/draft_cases.csv (drafts.py). Nothing is judged.
Like a live run, it needs --live and CSEVALS_LIVE=1.
"""

import os
import sys
import time
from pathlib import Path

from csevals import drafts, exit_codes, live_chat, masking, preflight, results, selection, settings, validate
from csevals.timeline import timeline_text
from csevals.trace import build_trace
from csevals.triage import journey_error
from csevals.validate_cases import text_in

USAGE = "Usage: csevals record <project folder> --live (--message TEXT | --case ID) [--agent A]"
VALUE_OPTIONS = ["--message", "--case", "--agent"]


def record_command(words):
    """csevals record. Exit code: 0 the chat went as planned, 1 a journey step failed, 2 to 4 a problem with
    the setup, a sign-in or the transport (exit_codes.py)."""
    options, problem = read_options(words)
    if problem != "":
        masking.say(problem)
        print(USAGE)
        return exit_codes.CONFIG
    if not options["live"] or os.environ.get("CSEVALS_LIVE") != "1":
        masking.say("record chats with the real agent, so it needs --live and CSEVALS_LIVE=1")
        return exit_codes.CONFIG
    loaded, problems, summary = validate.load_and_check(options["folder"])
    for problem in problems:
        masking.say(problem)
    if loaded is None:
        return exit_codes.CONFIG
    agent, case, problem = what_to_record(loaded, options)
    if problem != "":
        masking.say(problem)
        return exit_codes.CONFIG

    # Step 1: check the agent's variables and sign-in, as the preflight does, then chat.
    settings.load_env_file(loaded["folder"])
    code = check_ready(agent, loaded["folder"])
    if code != exit_codes.PASSED:
        return code
    masking.hide_names(agent)
    chat = live_chat.play_live(agent, case, loaded["folder"])

    # Step 2: show the chat, then save it and a draft row, when the agent sent anything at all.
    trace = build_trace(chat["turns"])
    masking.say(timeline_text(trace))
    if chat["journey"]["reason"] != "":
        masking.say("The chat ended (" + chat["journey"]["status"] + "): " + chat["journey"]["reason"])
    if count_replies(chat["turns"]) == 0:
        masking.say("The agent sent nothing, so nothing was saved.")
    else:
        saved = save_recording(agent, case, chat)
        draft = drafts.add_draft(agent, drafts.draft_row(case, trace))
        masking.say("Saved " + saved + " (masked). csevals run --replay plays it for its case.")
        masking.say("Draft row added to " + draft.name + ": check it, add what the agent's words must say,")
        masking.say("and copy it into a cases file.")
    return exit_code_of(chat["journey"])


def read_options(words):
    """The folder and the options of csevals record. Gives back (the options, a problem or "")."""
    options = {"folder": "", "live": False, "message": "", "case": "", "agent": ""}
    index = 0
    while index < len(words):
        word = words[index]
        if word in VALUE_OPTIONS:
            if index + 1 == len(words):
                return options, word + " needs a value"
            # The value of --message goes into options["message"], and so on (the name without its "--").
            options[word[2:]] = words[index + 1]
            index = index + 1
        elif word == "--live":
            options["live"] = True
        elif word.startswith("-"):
            return options, "Unknown option: " + word
        else:
            options["folder"] = word
        index = index + 1
    if options["folder"] == "":
        return options, "Which project? Give its folder."
    if options["message"] == "" and options["case"] == "":
        return options, "What should be sent to the agent? Give --message or --case."
    if options["message"] != "" and options["case"] != "":
        return options, "Give --message or --case, not both."
    return options, ""


def what_to_record(loaded, options):
    """The agent and the case to play. Gives back (agent, case, a problem or "")."""
    names = list(loaded["agents"])
    if options["agent"] != "":
        if options["agent"] not in names:
            return None, None, "No agent " + options["agent"] + " in this project."
        names = [options["agent"]]
    if options["case"] != "":
        found = selection.selected_cases(loaded, names, [options["case"]], "")
        if len(found) == 0:
            return None, None, "No enabled case " + options["case"] + " in this project."
        return loaded["agents"][found[0]["agent"]], found[0]["case"], ""
    if len(names) > 1:
        return None, None, "This project has several agents: choose one with --agent."
    # A new case id for the recording, from the time, like rec-20261224-101500.
    case = {"case_id": "rec-" + time.strftime("%Y%m%d-%H%M%S"), "message": options["message"]}
    return loaded["agents"][names[0]], case, ""


def check_ready(agent, project_folder):
    """Before the chat: the agent's variables are set and its sign-in works. Gives back an exit code."""
    codes = []
    for code, words in preflight.agent_problems(agent, project_folder, sys.stdin.isatty()):
        masking.say(words)
        codes.append(code)
    return exit_codes.first_to_fix(codes)


def count_replies(turns):
    """How many activities the agent sent in the whole chat."""
    count = 0
    for turn in turns:
        count = count + len(turn["replies"])
    return count


def save_recording(agent, case, chat):
    """Save the chat, masked, where csevals run --replay looks for the case's recording. Gives back where."""
    name = text_in(case, "case_id") + ".json"
    about = "Recorded with csevals record on " + time.strftime("%Y-%m-%d")
    about = about + " over " + chat["transport"] + "."
    results.write_json(Path(agent["folder"]) / "recordings" / name, {"about": about, "turns": chat["turns"]})
    return "agents/" + agent["name"] + "/recordings/" + name


def exit_code_of(journey):
    """0 when the chat went as planned, 1 when a journey step failed, else the code of the problem."""
    if journey["status"] == "error":
        return exit_codes.ERROR_CODES[journey_error(journey)]
    if journey["status"] == "failed":
        return exit_codes.FAILED
    return exit_codes.PASSED
