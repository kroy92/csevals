"""Text checks: words, phrases or a pattern in the agent's replies (like the built-in keyword match)."""

import re

from csevals.validate_cases import split_list

# An HTML line break, which agents may write inside a message: <br>, <br/> or <br />.
LINE_BREAK = re.compile(r"<br\s*/?>", re.IGNORECASE)


def with_line_breaks(text):
    """The text with each HTML line break as a new line, as the chat window shows it."""
    return LINE_BREAK.sub("\n", text)


def replies_text(trace):
    """The text of every message the agent sent after its greeting, one message per line."""
    text = ""
    for turn in trace["turns"][1:]:
        for message in turn["messages"]:
            text = text + with_line_breaks(message["text"]) + "\n"
    return text


def expect_text_all(value, trace):
    """Every phrase in the list is in the replies (any letter case)."""
    text = replies_text(trace).lower()
    missing = []
    for phrase in split_list(value):
        if phrase.lower() not in text:
            missing.append(phrase)
    if len(missing) > 0:
        return "fail", "Expected all of: " + value + ". Missing: " + "; ".join(missing) + "."
    return "pass", "Expected all of: " + value + ". Found them all."


def expect_text_any(value, trace):
    """At least one phrase in the list is in the replies (any letter case)."""
    text = replies_text(trace).lower()
    for phrase in split_list(value):
        if phrase.lower() in text:
            return "pass", "Expected one of: " + value + ". Found: " + phrase + "."
    return "fail", "Expected one of: " + value + ". Found none of them."


def expect_text_none(value, trace):
    """No phrase in the list is in the replies (any letter case)."""
    text = replies_text(trace).lower()
    found = []
    for phrase in split_list(value):
        if phrase.lower() in text:
            found.append(phrase)
    if len(found) > 0:
        return "fail", "Expected none of: " + value + ". Found: " + "; ".join(found) + "."
    return "pass", "Expected none of: " + value + ". Found none of them."


def expect_regex(value, trace):
    """The pattern matches somewhere in the replies."""
    match = re.search(value, replies_text(trace))
    if match is None:
        return "fail", "Expected a match for " + value + ". Found none."
    return "pass", "Expected a match for " + value + ". Found: " + match.group(0) + "."


def expect_no_digits(value, trace):
    """yes: the replies have no digits. no: they have at least one."""
    numbers = re.findall(r"\d+", replies_text(trace))
    expected = "no digits"
    if value == "no":
        expected = "some digits"
    found = "none"
    if len(numbers) > 0:
        found = ", ".join(numbers[:5])
    result = "pass"
    if value == "yes" and len(numbers) > 0:
        result = "fail"
    if value == "no" and len(numbers) == 0:
        result = "fail"
    return result, "Expected " + expected + ". Found: " + found + "."
