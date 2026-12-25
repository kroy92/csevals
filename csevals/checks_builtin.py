"""Built-in feature checks: greeting, fallback, handoff, end, errors, sign-in, citations and speed."""

from csevals.validate_cases import listed, split_list

# The default Fallback message is "I'm sorry, I'm not sure how to help with that. Can you try rephrasing?"
FALLBACK_TEXT = "not sure how to help with that"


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
    flipped = "no"
    if value == "no":
        flipped = "yes"
    return yes_no(flipped, event_turns(trace, "error"), "error reply")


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
