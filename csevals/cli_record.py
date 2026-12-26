"""csevals record: chat once with the real agent and save the chat, to see what the agent really sends
before writing a case's checks.

What is sent is one message (--message) or a case from the agent's cases files (--case). The chat is saved,
masked, as agents/<agent>/recordings/<case id>.json, which csevals run --replay plays back for that case.
Nothing is judged. Like a live run, it needs --live and CSEVALS_LIVE=1.

A draft row for a cases file is also added to agents/<agent>/draft_cases.csv. It lists what the chat showed
that a plain check can test: quick replies, cards, citations, tools and the built-in events. A person checks
the row, adds what the agent's words must say (like expect_text_any), and copies it into a cases file.
"""

import csv
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

from csevals import checks, cli_run, exit_codes, live_chat, masking, preflight, results, settings, validate
from csevals.checks_cards import all_cards
from csevals.timeline import timeline_text
from csevals.trace import build_trace
from csevals.validate_cases import text_in

USAGE = "Usage: csevals record <project folder> --live (--message TEXT | --case ID) [--agent A]"
VALUE_OPTIONS = ["--message", "--case", "--agent"]
DRAFT_COLUMNS = [
    "case_id",
    "journey",
    "message",
    "expect_greeting",
    "expect_suggested",
    "expect_card_heading",
]
DRAFT_COLUMNS = DRAFT_COLUMNS + ["expect_card_inputs", "expect_buttons", "expect_citations"]
DRAFT_COLUMNS = DRAFT_COLUMNS + ["expect_citation_source", "tools_all", "expect_fallback", "expect_handoff"]
DRAFT_COLUMNS = DRAFT_COLUMNS + ["expect_end_of_conversation", "expect_sign_in_card", "expect_no_error"]
# The yes/no checks that get "yes" when the chat showed what they look for.
SEEN_COLUMNS = ["expect_greeting", "expect_fallback", "expect_handoff", "expect_end_of_conversation"]
SEEN_COLUMNS = SEEN_COLUMNS + ["expect_sign_in_card"]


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
        draft = add_draft(agent, draft_row(case, trace))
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
        found = cli_run.selected_cases(loaded, names, [options["case"]], "")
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
        return exit_codes.ERROR_CODES[exit_codes.journey_error(journey)]
    if journey["status"] == "failed":
        return exit_codes.FAILED
    return exit_codes.PASSED


def draft_row(case, trace):
    """The case's id, journey and message, and a value for each check the chat showed something for."""
    row = {"case_id": text_in(case, "case_id"), "journey": text_in(case, "journey")}
    row["message"] = text_in(case, "message")
    for column in SEEN_COLUMNS:
        result, reason = checks.CHECKS[column]("yes", trace)
        if result == "pass":
            row[column] = "yes"
    # A case expects no On Error reply unless it says "no", so the draft says "no" when there was one.
    result, reason = checks.CHECKS["expect_no_error"]("yes", trace)
    if result == "fail":
        row["expect_no_error"] = "no"

    quick_replies = []
    for turn in trace["turns"]:
        add_new(quick_replies, turn["suggested_actions"])
    row["expect_suggested"] = "; ".join(quick_replies)
    add_cards(row, trace)
    add_citations(row, trace)
    tools = []
    for call in trace["tool_calls"]:
        add_new(tools, [call["short_name"]])
    row["tools_all"] = "; ".join(tools)
    return row


def add_cards(row, trace):
    """The first card's heading (the check takes one), and every card's input boxes and buttons."""
    headings = []
    inputs = []
    buttons = []
    for card in all_cards(trace):
        add_new(headings, [card["heading"]])
        add_new(inputs, card["inputs"])
        add_new(buttons, card["buttons"])
    if len(headings) > 0:
        row["expect_card_heading"] = headings[0]
    row["expect_card_inputs"] = "; ".join(inputs)
    row["expect_buttons"] = "; ".join(buttons)


def add_citations(row, trace):
    """The number of citations, and each cited site (like www.gov.uk) or, without an address, its name."""
    sources = []
    for citation in trace["citations"]:
        source = urlparse(citation["url"]).netloc
        if source == "":
            source = citation["name"]
        add_new(sources, [source])
    if len(trace["citations"]) > 0:
        row["expect_citations"] = str(len(trace["citations"]))
    row["expect_citation_source"] = "; ".join(sources)


def add_new(found, items):
    """Add each item that is not empty and not in the list yet."""
    for item in items:
        if item != "" and item not in found:
            found.append(item)


def add_draft(agent, row):
    """Add the row, masked, to agents/<agent>/draft_cases.csv (column names first in a new file)."""
    path = Path(agent["folder"]) / "draft_cases.csv"
    is_new = not path.is_file()
    masked = {}
    for column in row:
        masked[column] = masking.mask_text(row[column])
    with open(path, "a", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=DRAFT_COLUMNS)
        if is_new:
            writer.writeheader()
        writer.writerow(masked)
    return path
