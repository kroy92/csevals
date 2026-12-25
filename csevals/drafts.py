"""A draft row for a cases file, filled in from a recorded chat (csevals record).

It lists what the chat showed that a plain check can test: quick replies, cards, citations, tools and the
built-in events. A person checks the row, adds what the agent's words must say (like expect_text_any), and
copies it into one of the agent's cases files.
"""

import csv
from pathlib import Path
from urllib.parse import urlparse

from csevals import checks, masking
from csevals.checks_cards import all_cards
from csevals.validate_cases import text_in

COLUMNS = ["case_id", "journey", "message", "expect_greeting", "expect_suggested", "expect_card_heading"]
COLUMNS = COLUMNS + ["expect_card_inputs", "expect_buttons", "expect_citations", "expect_citation_source"]
COLUMNS = COLUMNS + ["tools_all", "expect_fallback", "expect_handoff", "expect_end_of_conversation"]
COLUMNS = COLUMNS + ["expect_sign_in_card", "expect_no_error"]
# The yes/no checks that get "yes" when the chat showed what they look for.
SEEN_COLUMNS = ["expect_greeting", "expect_fallback", "expect_handoff", "expect_end_of_conversation"]
SEEN_COLUMNS = SEEN_COLUMNS + ["expect_sign_in_card"]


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
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        if is_new:
            writer.writeheader()
        writer.writerow(masked)
    return path
