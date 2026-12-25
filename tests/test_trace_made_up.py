"""Tests for trace.py with small made-up replies: citations, built-in features, timings and tools."""

from microsoft_agents.activity import Activity
from microsoft_agents.activity.entity.ai_entity import AIEntity

from csevals import timeline, trace

# Made up, in the shape of the SDK's AIEntity: an answer that cites the leave policy.
LEAVE_POLICY = {
    "@type": "DigitalDocument",
    "name": "Leave policy",
    "url": "https://example.com/leave",
    "abstract": "Staff get 20 days of leave a year.",
}
CITATION_ENTITY = {
    "type": "https://schema.org/Message",
    "@type": "Message",
    "@context": "https://schema.org",
    "citation": [{"@type": "Claim", "position": 1, "appearance": LEAVE_POLICY}],
}
ANSWER = {"type": "message", "text": "You get 20 days of leave a year [1].", "entities": [CITATION_ENTITY]}


def trace_of(chat):
    """The trace of a made-up chat. chat[0] is the greeting, then one reply per thing sent."""
    turns = []
    for replies in chat:
        for activity in replies:
            Activity.model_validate(activity)  # every made-up activity has the SDK's shape
        turns.append({"note": "made up", "sent": None, "replies": replies})
    return trace.build_trace(turns)


def test_citations_are_found_with_their_turn():
    AIEntity.model_validate(CITATION_ENTITY)
    result = trace_of([[], [ANSWER]])

    assert result["citations"] == [
        {
            "turn": 1,
            "position": 1,
            "name": "Leave policy",
            "url": "https://example.com/leave",
            "abstract": "Staff get 20 days of leave a year.",
            "text": "",
        }
    ]
    assert result["turns"][1]["citations"] == result["citations"]
    assert "citation 1: Leave policy https://example.com/leave" in timeline.timeline_text(result)


def test_handoff_errors_throttling_sign_in_and_end():
    # The error and throttling texts are the ones Microsoft documents for Copilot Studio.
    system_error = "Sorry, something unexpected happened. Error code: SystemError. Conversation ID: <id-1>."
    rate_limit = "Try again later. Error Code: GenAIToolPlannerRateLimitReached Conversation Id: <id-1>"
    usage_limit = "This agent is currently unavailable. It has reached its usage limit."
    sign_in_card = {"contentType": "application/vnd.microsoft.card.oauth", "content": {}}
    replies = [
        {"type": "event", "name": "handoff.initiate", "value": {"va_LastTopic": "Escalate"}},
        {"type": "message", "text": system_error},
        {"type": "message", "text": rate_limit},
        {"type": "message", "text": usage_limit},
        {"type": "message", "attachments": [sign_in_card]},
        {"type": "endOfConversation", "code": "completedSuccessfully"},
    ]
    found = []
    for event in trace_of([[], replies])["events"]:
        found.append([event["turn"], event["kind"], event["detail"]])

    assert found == [
        [1, "handoff", ""],
        [1, "error", "SystemError"],
        [1, "throttled", "GenAIToolPlannerRateLimitReached"],
        [1, "throttled", "usage limit"],
        [1, "sign_in", "application/vnd.microsoft.card.oauth"],
        [1, "end", "completedSuccessfully"],
    ]


def test_timings_come_from_received_ms():
    empty_typing = {"type": "typing", "received_ms": 120}
    status = {"type": "typing", "text": "Working on it", "received_ms": 400}
    status["entities"] = [{"type": "streaminfo", "streamType": "informative", "streamSequence": 1}]
    done = {"type": "message", "text": "Done.", "received_ms": 2900}
    result = trace_of([[], [empty_typing, status, done]])

    # The empty typing activity shows nothing, so the first reply is the "Working on it" status.
    assert result["turns"][1]["first_reply_ms"] == 400
    assert result["turns"][1]["latency_ms"] == 2900
    assert result["turns"][1]["chunks"] == 0  # a status is not a piece of the answer
    assert "Turn 1: made up | first reply after 0.4 s | done after 2.9 s" in timeline.timeline_text(result)


def test_tools_in_order_and_one_that_never_finished():
    weather = {"stepId": "s1", "taskDialogId": "contoso_agent.action.GetWeather", "type": "Action"}
    weather["state"] = "inProgress"
    arguments = {"stepId": "s1", "arguments": {"city": "Pune"}}
    goodbye = {"stepId": "s2", "taskDialogId": "contoso_agent.topic.Goodbye", "type": "CustomTopic"}
    unknown_step = {"stepId": "s9", "state": "completed"}
    replies = [
        {"type": "event", "name": "DynamicPlanStepTriggered", "value": weather},
        {"type": "event", "name": "DynamicPlanStepBindUpdate", "value": arguments},
        {"type": "event", "name": "DynamicPlanStepTriggered", "value": goodbye},
        {"type": "event", "name": "DynamicPlanStepFinished", "value": unknown_step},
    ]
    calls = trace_of([[], replies])["tool_calls"]

    # The finished event for an unknown step "s9" is skipped, not an error.
    assert len(calls) == 2
    assert calls[0]["order"] == 1
    assert calls[0]["short_name"] == "GetWeather"
    assert calls[0]["arguments"] == {"city": "Pune"}
    assert calls[0]["state"] == "inProgress"
    assert calls[0]["finished_turn"] is None
    assert calls[0]["execution_s"] is None
    assert calls[1]["order"] == 2
    assert calls[1]["short_name"] == "Goodbye"
