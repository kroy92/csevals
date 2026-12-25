"""Small made-up chats for the check tests, already turned into traces. Each name says what is in it."""

from csevals import cards, trace


def message(text):
    """A made-up agent message."""
    return {"type": "message", "text": text}


def card_message(heading, inputs, buttons):
    """A made-up message with an Adaptive Card: a heading, text boxes (by id) and Submit buttons."""
    body = [{"type": "TextBlock", "text": heading}]
    for input_id in inputs:
        body.append({"type": "Input.Text", "id": input_id})
    actions = []
    for title in buttons:
        actions.append({"type": "Action.Submit", "title": title})
    card = {"type": "AdaptiveCard", "body": body, "actions": actions}
    return {"type": "message", "attachments": [{"contentType": cards.ADAPTIVE_CARD, "content": card}]}


def event(name, value):
    """A made-up event from the agent, like a planner step."""
    return {"type": "event", "name": name, "value": value}


def trace_of(chat):
    """The trace of a made-up chat. chat[0] is the greeting, then one reply per message sent."""
    turns = [{"note": "open a new chat", "sent": None, "replies": chat[0]}]
    for replies in chat[1:]:
        turns.append({"note": "made up", "sent": {"type": "message"}, "replies": replies})
    return trace.build_trace(turns)


HELLO = [message("Hello, I'm the HR helper.")]

# A leave question answered with a quick reply, then a leave form.
ANSWER = message("You get 20 days of leave a year. Apply in the HR portal.")
APPLY = {"type": "imBack", "title": "How do I apply?", "value": "How do I apply?"}
ANSWER["suggestedActions"] = {"actions": [APPLY]}
LEAVE_FORM = card_message("Leave request", ["startDate", "days"], ["Submit", "Cancel"])
LEAVE = trace_of([HELLO, [ANSWER], [LEAVE_FORM]])

# No greeting, and no digits in the reply.
NO_DIGITS = trace_of([[], [message("Please ask the HR team.")]])

# A form after the end text, and one before it.
CARD_AFTER_END = trace_of([HELLO, [message("Status: DONE")], [card_message("Rate us", ["stars"], ["Send"])]])
NAME_FORM = card_message("Your name", ["name"], ["Next"])
THANKS = card_message("Thanks", [], ["Close"])
CARD_BEFORE_END = trace_of([HELLO, [NAME_FORM], [message("Status: DONE"), THANKS]])

# On Direct Line the greeting comes after the startConversation event.
DIRECT_LINE = trace.build_trace(
    [
        {"note": "open a new chat", "sent": None, "replies": []},
        {
            "note": "event",
            "sent": {"type": "event", "name": "startConversation"},
            "replies": [message("Hi!")],
        },
    ]
)

# Built-in topics: the default fallback message, a handoff and an end; an error and a sign-in card.
FALLBACK = message("I'm sorry, I'm not sure how to help with that. Can you try rephrasing?")
SUPPORT = trace_of([HELLO, [FALLBACK], [event("handoff.initiate", {}), {"type": "endOfConversation"}]])
SIGN_IN_CARD = {"type": "message", "attachments": [{"contentType": "application/vnd.microsoft.card.oauth"}]}
PROBLEMS = trace_of([HELLO, [message("Error code: SystemError. Conversation ID: <id-1>."), SIGN_IN_CARD]])
FALLBACK_STEP = {"stepId": "f1", "taskDialogId": "contoso_agent.topic.Fallback", "type": "CustomTopic"}
FALLBACK_TOPIC = trace_of([HELLO, [event("DynamicPlanStepTriggered", FALLBACK_STEP)]])

# Two planner tools: GetWeather finished, Goodbye is still running.
WEATHER = {"stepId": "s1", "taskDialogId": "contoso_agent.action.GetWeather", "type": "Action"}
GOODBYE = {"stepId": "s2", "taskDialogId": "contoso_agent.topic.Goodbye", "type": "CustomTopic"}
GOODBYE["state"] = "inProgress"
FINISHED = {"stepId": "s1", "state": "completed", "executionTime": "00:00:01.5"}
TOOLS = trace_of(
    [
        HELLO,
        [
            event("DynamicPlanStepTriggered", WEATHER),
            event("DynamicPlanStepBindUpdate", {"stepId": "s1", "arguments": {"city": "Pune"}}),
            event("DynamicPlanStepFinished", FINISHED),
            event("DynamicPlanStepTriggered", GOODBYE),
        ],
    ]
)

# An answer that cites the leave policy.
CITED_ANSWER = message("You get 20 days of leave a year [1].")
CITATION = {"position": 1, "appearance": {"name": "Leave policy", "url": "https://example.com/leave"}}
CITED_ANSWER["entities"] = [{"type": "https://schema.org/Message", "citation": [CITATION]}]
CITED = trace_of([HELLO, [CITED_ANSWER]])

# A turn with timings: a status after 0.4 s, the answer after 2.9 s.
STATUS = {"type": "typing", "text": "Working on it", "received_ms": 400}
TIMED = trace_of([HELLO, [STATUS, {"type": "message", "text": "Done.", "received_ms": 2900}]])
