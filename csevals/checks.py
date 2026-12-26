"""Run the plain-code checks a case asks for: one check for each check column the case fills in.

Every check gets the text in its column and the chat's trace. It gives back a result ("pass", "fail", or
"invalid" when it could not check anything) and a reason that says what was expected and what was found.
This file has the text checks (words, phrases or a pattern in the agent's replies, like the built-in keyword
match) and the checks of built-in features (greeting, fallback, handoff, end, errors, sign-in, citations and
speed). The card checks are in checks_cards.py, the tool checks in checks_tools.py, Exact match and Text
match in similarity.py, and a project's own checks in checks_custom.py.
"""

import re

from csevals import checks_cards, checks_custom, checks_tools, similarity
from csevals.project import listed, split_list, text_in
from csevals.trace import with_line_breaks

# The default Fallback message is "I'm sorry, I'm not sure how to help with that. Can you try rephrasing?"
FALLBACK_TEXT = "not sure how to help with that"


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


def yes_no(value, found, what):
    """yes needs what was looked for, no needs it to be missing. found says where it was seen."""
    expected = what
    if value == "no":
        expected = "no " + what
    reason = "Expected " + expected + ". Found: " + listed(found) + "."
    if value == "yes" and len(found) > 0:
        return "pass", reason
    if value == "no" and len(found) == 0:
        return "pass", reason
    return "fail", reason


def event_turns(trace, kind):
    """Where a special event of this kind happened, like ["turn 3"] or ["turn 2 (SystemError)"]."""
    found = []
    for event in trace["events"]:
        if event["kind"] == kind:
            place = "turn " + str(event["turn"])
            if event["detail"] != "":
                place = place + " (" + event["detail"] + ")"
            found.append(place)
    return found


def expect_greeting(value, trace):
    """yes: the agent greets before the person says anything. no: it does not."""
    found = []
    if len(trace["turns"][0]["messages"]) > 0:
        found.append("turn 0")
    elif len(trace["turns"]) > 1:
        # On Direct Line the agent greets only after the startConversation event: in the first step's reply.
        second = trace["turns"][1]
        if second["sent_type"] == "event" and len(second["messages"]) > 0:
            found.append("turn 1")
    return yes_no(value, found, "greeting")


def expect_fallback(value, trace):
    """yes: the Fallback topic answered (it ran, or its default message was sent). no: it did not."""
    found = []
    for call in trace["tool_calls"]:
        if call["short_name"] == "Fallback":
            found.append("turn " + str(call["triggered_turn"]))
    for turn in trace["turns"]:
        for message in turn["messages"]:
            if FALLBACK_TEXT in message["text"].lower():
                found.append("turn " + str(turn["index"]))
    return yes_no(value, found, "fallback answer")


def expect_handoff(value, trace):
    """yes: the agent handed the chat over to a person (handoff.initiate). no: it did not."""
    return yes_no(value, event_turns(trace, "handoff"), "handoff")


def expect_end_of_conversation(value, trace):
    """yes: the agent ended the conversation. no: it did not."""
    return yes_no(value, event_turns(trace, "end"), "end of conversation")


def expect_no_error(value, trace):
    """yes (the default): no On Error reply. no: there is one. Throttling is not counted as an error here."""
    found = event_turns(trace, "error")
    if value == "yes":
        reason = "Expected no error reply. Found: " + listed(found) + "."
        if len(found) == 0:
            return "pass", reason
        return "fail", reason
    reason = "Expected error reply. Found: " + listed(found) + "."
    if len(found) > 0:
        return "pass", reason
    return "fail", reason


def expect_sign_in_card(value, trace):
    """yes: the agent asked the person to sign in. no: it did not."""
    return yes_no(value, event_turns(trace, "sign_in"), "sign-in card")


def expect_citations(value, trace):
    """The answers have at least this many citations."""
    count = len(trace["citations"])
    reason = "Expected at least " + value + " citations. Found: " + str(count) + "."
    if count >= int(value):
        return "pass", reason
    return "fail", reason


def expect_citation_source(value, trace):
    """Every source in the list is cited: a citation's name or web address contains it (any letter case)."""
    cited = []
    for citation in trace["citations"]:
        cited.append(citation["name"] + " " + citation["url"])
    missing = []
    for source in split_list(value):
        if not is_cited(source, cited):
            missing.append(source)
    reason = "Expected sources: " + value + ". Cited: " + listed(cited) + "."
    if len(missing) > 0:
        return "fail", reason
    return "pass", reason


def is_cited(source, cited):
    """True when one of the cited names or web addresses contains source."""
    for text in cited:
        if source.lower() in text.lower():
            return True
    return False


def max_turn_ms(value, trace):
    """No turn took longer than this, from sending to the agent's last reply (milliseconds)."""
    return slowest(value, trace, "latency_ms", "each turn done within")


def max_first_reply_ms(value, trace):
    """In every turn the agent's first reply came within this many milliseconds."""
    return slowest(value, trace, "first_reply_ms", "each first reply within")


def slowest(value, trace, key, expected):
    """Compare the slowest measured turn with the limit. Invalid when the chat has no timings."""
    worst = None
    worst_turn = 0
    for turn in trace["turns"][1:]:
        if turn[key] is None:
            continue
        if worst is None or turn[key] > worst:
            worst = turn[key]
            worst_turn = turn["index"]
    if worst is None:
        return "invalid", "This chat has no timings (its replies have no received_ms)."
    reason = "Expected " + expected + " " + value + " ms. Slowest: " + str(worst) + " ms"
    reason = reason + ", in turn " + str(worst_turn) + "."
    if worst > int(value):
        return "fail", reason
    return "pass", reason


# Each check column, and the function that checks it.
CHECKS = {
    "expect_text_all": expect_text_all,
    "expect_text_any": expect_text_any,
    "expect_text_none": expect_text_none,
    "expect_regex": expect_regex,
    "expect_no_digits": expect_no_digits,
    "expect_card_heading": checks_cards.expect_card_heading,
    "expect_card_inputs": checks_cards.expect_card_inputs,
    "expect_buttons": checks_cards.expect_buttons,
    "expect_suggested": checks_cards.expect_suggested,
    "no_card_after": checks_cards.no_card_after,
    "expect_greeting": expect_greeting,
    "expect_fallback": expect_fallback,
    "expect_handoff": expect_handoff,
    "expect_end_of_conversation": expect_end_of_conversation,
    "expect_no_error": expect_no_error,
    "expect_sign_in_card": expect_sign_in_card,
    "expect_citations": expect_citations,
    "expect_citation_source": expect_citation_source,
    "max_turn_ms": max_turn_ms,
    "max_first_reply_ms": max_first_reply_ms,
    "tools_all": checks_tools.tools_all,
    "tools_any": checks_tools.tools_any,
    "tools_in_order": checks_tools.tools_in_order,
    "tools_forbidden": checks_tools.tools_forbidden,
    "tool_args": checks_tools.tool_args,
    "tool_outcome": checks_tools.tool_outcome,
}


def run_checks(case, trace, custom_checks):
    """Run every check the case fills in, then its custom checks. Gives back a list of grades."""
    # custom_checks is the agent's checks.py, from checks_custom.load_custom_checks (None if it has none).
    grades = []
    for column in CHECKS:
        value = text_in(case, column)
        if column == "expect_no_error" and value == "":
            value = "yes"  # checked unless the case says no
        if value != "":
            result, reason = CHECKS[column](value, trace)
            grades.append({"check": column, "result": result, "reason": reason})
    # Exact match and Text match need two columns (expected_answer and their own), so they get the whole case.
    for grade in similarity.answer_checks(case, trace):
        grades.append(grade)
    for grade in checks_custom.run_custom(text_in(case, "custom"), case, trace, custom_checks):
        grades.append(grade)
    return grades
