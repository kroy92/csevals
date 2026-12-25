"""The trace of a chat: what the agent sent in each turn, which tools it used, citations and special events.

It reads the turns of a journey or a recording and never changes them. A live transport adds "received_ms"
to each reply (milliseconds after our message was sent), which gives the timings. Without it there are none.
"""

from csevals import buttons, cards
from csevals.trace_features import cards_in_text, citations_of, special_events
from csevals.trace_tools import tool_calls_of


def build_trace(turns):
    """The whole trace of a chat: a summary of each turn, the tool calls, all citations and special events."""
    trace = {"turns": [], "tool_calls": tool_calls_of(turns), "citations": [], "events": []}
    for index in range(len(turns)):
        summary = summarize_turn(index, turns[index])
        trace["turns"].append(summary)
        for citation in summary["citations"]:
            trace["citations"].append(citation)
        for event in special_events(turns[index]["replies"], index):
            trace["events"].append(event)
    return trace


def summarize_turn(index, turn):
    """What happened in one turn: messages and their cards, quick replies, events, citations, timings."""
    replies = turn["replies"]
    first_reply_ms, latency_ms = timings(replies)
    # What we sent: "message", "event", "invoke" ... ("" for the greeting, a wait or a recording's turn).
    sent_type = ""
    if turn.get("sent"):
        sent_type = turn["sent"].get("type", "")
    return {
        "index": index,
        "note": turn.get("note", ""),
        "sent_type": sent_type,
        "messages": messages_of(replies),
        "suggested_actions": titles_of(buttons.quick_replies(replies)),
        "events": event_names(replies),
        "citations": citations_of(replies, index),
        "chunks": chunks_of(replies),
        "first_reply_ms": first_reply_ms,
        "latency_ms": latency_ms,
    }


def messages_of(replies):
    """Each message in order: its text and its cards. Streamed pieces are left out (see chunks_of)."""
    messages = []
    for activity in replies:
        if activity.get("type") != "message":
            continue
        text = activity.get("text") or ""
        found = []
        for attachment in activity.get("attachments") or []:
            if attachment.get("contentType") == cards.ADAPTIVE_CARD:
                found.append(card_summary(attachment["content"]))
        for card in cards_in_text(text):
            found.append(card)
        if text != "" or len(found) > 0:
            messages.append({"text": text, "cards": found})
    return messages


def card_summary(card):
    """The heading (first text block), input ids and button titles of one Adaptive Card."""
    heading = ""
    for part in cards.parts_of(card, []):
        if part["type"] == "TextBlock" and heading == "":
            heading = str(part.get("text", ""))
    inputs = []
    for box in cards.inputs_of(card):
        inputs.append(str(box.get("id")))
    buttons_list = titles_of(cards.buttons_of(card))
    return {"heading": heading, "inputs": inputs, "buttons": buttons_list, "in_text": False}


def titles_of(buttons_list):
    """The titles of some buttons."""
    titles = []
    for button in buttons_list:
        titles.append(str(button.get("title")))
    return titles


def event_names(replies):
    """The names of the events in a reply, known or not."""
    names = []
    for activity in replies:
        if activity.get("type") == "event":
            names.append(str(activity.get("name")))
    return names


def chunks_of(replies):
    """How many streamed pieces of text came before the final message."""
    count = 0
    for activity in replies:
        if activity.get("type") == "typing" and stream_type(activity) == "streaming":
            count = count + 1
    return count


def stream_type(activity):
    """The streamType of an activity ("informative", "streaming" or "final"), or "" if it was not streamed."""
    for entity in activity.get("entities") or []:
        if entity.get("type") == "streaminfo":
            return entity.get("streamType", "")
    return ""


def timings(replies):
    """(first reply, last activity), in milliseconds after sending. None when they were not measured."""
    first = None
    last = None
    for activity in replies:
        if activity.get("received_ms") is None:
            continue
        if first is None and shows_something(activity):
            first = activity["received_ms"]
        last = activity["received_ms"]
    return first, last


def shows_something(activity):
    """True for what a person sees: a message, or a typing activity with text (streamed text or a status)."""
    if activity.get("type") == "message":
        return True
    if activity.get("type") == "typing" and activity.get("text"):
        return True
    return False
