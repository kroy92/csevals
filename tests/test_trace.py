"""Tests for trace.py, trace_tools.py and timeline.py: on the recorded quiz (the proof of concept's lesson
3), with small made-up replies, and with the toolCall entities a Microsoft Copilot harness agent sends."""

from pathlib import Path

import replay_transport
from microsoft_agents.activity import Activity
from microsoft_agents.activity.entity.ai_entity import AIEntity

from csevals import checks_tools, journeys, project, timeline, trace

HERE = Path(__file__).resolve().parent
RECORDING = replay_transport.load_recording(HERE / "fixtures" / "recordings" / "quiz_session1_full.json")
TRACE = trace.build_trace(RECORDING["turns"])


def block_of(text, number):
    """The lines of one turn in a timeline."""
    start = text.index("Turn " + str(number) + ":")
    end = text.find("\nTurn ", start)
    if end == -1:
        end = len(text)
    return text[start:end]


def test_one_tool_joined_across_turns():
    # Lesson 3: the quiz topic starts in turn 1 and finishes in turn 15, 77.82 seconds later.
    assert len(TRACE["tool_calls"]) == 1
    call = TRACE["tool_calls"][0]
    assert call["name"] == "contoso_LearningSessionQuiz.topic.StartSessionAssessment"
    assert call["short_name"] == "StartSessionAssessment"
    assert call["type"] == "CustomTopic"
    assert call["arguments"] == {}
    assert call["state"] == "completed"
    assert call["execution_s"] == 77.82
    assert call["displayed_cost"] == 7
    assert call["triggered_turn"] == 1
    assert call["finished_turn"] == 15


def test_turn_summaries():
    heading = "Which session category would you like to explore?"
    first_card = {"heading": heading, "inputs": ["categoryName"], "buttons": ["Continue"], "in_text": False}
    assert TRACE["turns"][1]["messages"] == [{"text": "", "cards": [first_card]}]
    assert TRACE["turns"][1]["sent_type"] == ""  # the recording keeps notes, not what was sent
    planner = ["DynamicPlanReceived", "DynamicPlanStepTriggered", "DynamicPlanStepBindUpdate"]
    assert TRACE["turns"][1]["events"] == planner
    assert TRACE["turns"][3]["suggested_actions"] == ["Yes", "No"]
    assert TRACE["turns"][14]["messages"][-1]["cards"][0]["inputs"] == ["shortAnswer"]


def test_streamed_pieces_are_counted_but_are_not_messages():
    last_turn = TRACE["turns"][15]
    assert last_turn["chunks"] == 14
    assert len(last_turn["messages"]) == 2  # the result, and "Would you like to rewatch ...?"
    assert "Result:** FAIL" in last_turn["messages"][0]["text"]


def test_a_recording_without_received_ms_has_no_timings():
    for turn in TRACE["turns"]:
        assert turn["first_reply_ms"] is None
        assert turn["latency_ms"] is None
    assert TRACE["citations"] == []
    assert TRACE["events"] == []


def test_the_timeline_shows_each_tool_where_it_started_and_finished():
    text = timeline.timeline_text(TRACE)
    turn_1 = block_of(text, 1)
    assert "tool started: StartSessionAssessment (CustomTopic), arguments {}" in turn_1
    card_line = 'card: "Which session category would you like to explore?" inputs: categoryName [Continue]'
    assert card_line in turn_1
    turn_15 = block_of(text, 15)
    assert "tool finished: StartSessionAssessment, completed in 77.82 s, cost 7" in turn_15
    assert "streamed in 14 pieces" in turn_15


def test_a_journeys_turns_give_the_same_trace():
    agent = project.load_agent(HERE.parent / "examples" / "quiz" / "agents" / "quiz")
    case = agent["case_files"][0]["rows"][0]["values"]
    chat, greeting = replay_transport.start(RECORDING)
    result = journeys.run_journey(agent["journeys"]["take_quiz"], case, replay_transport, chat, greeting, 7)

    assert trace.build_trace(result["turns"])["tool_calls"] == TRACE["tool_calls"]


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


STARTED = {
    "type": "toolCall",
    "toolCallId": "call-1",
    "toolName": "CSEGetorderstatus",
    "toolDisplayName": "CSE Get order status",
    "componentSchemaName": "contoso_copilot.tool.CSEGetorderstatus_j-d",
    "toolCategory": "Flow",
    "status": "started",
    "filledParameters": {"text": "1001"},
}


def tool_entity(more):
    """The order tool's toolCall entity, with more fields (like its status) changed or added."""
    entity = dict(STARTED)
    for key in more:
        entity[key] = more[key]
    return entity


def test_each_tool_call_entity_pair_becomes_one_call():
    finished = tool_entity({"status": "completed", "durationMs": 1968, "result": '{"status":"Shipped"}'})
    search = {"type": "toolCall", "toolCallId": "call-2", "toolName": "web_search", "status": "started"}
    replies = [
        {"type": "typing", "text": "Calling CSE Get order status...", "entities": [STARTED]},
        {"type": "typing", "text": "CSE Get order status completed", "entities": [finished]},
        {"type": "typing", "text": "Calling web_search...", "entities": [search]},
        {"type": "message", "text": "Order 1001 has shipped."},
    ]
    for activity in replies:
        Activity.model_validate(activity)  # every made-up activity has the SDK's shape
    turns = [{"note": "open a new chat", "sent": None, "replies": []}]
    turns.append({"note": "type 'What's the status of order 1001?'", "sent": None, "replies": replies})
    result = trace.build_trace(turns)
    calls = result["tool_calls"]

    assert len(calls) == 2
    assert calls[0]["short_name"] == "CSEGetorderstatus"
    assert calls[0]["name"] == "contoso_copilot.tool.CSEGetorderstatus_j-d"
    assert calls[0]["arguments"] == {"text": "1001"}
    assert calls[0]["state"] == "completed"
    assert calls[0]["execution_s"] == 1.97
    assert calls[0]["observation"] == '{"status":"Shipped"}'
    assert calls[0]["finished_turn"] == 1
    # A knowledge search has no component of its own; this one never said it finished.
    assert calls[1]["name"] == "web_search"
    assert calls[1]["state"] == "started"
    assert calls[1]["finished_turn"] is None

    # So the plain tool checks work as they do for a standard harness agent's planner.
    assert checks_tools.tools_all("CSEGetorderstatus", result)[0] == "pass"
    assert checks_tools.tool_args("CSEGetorderstatus.text=1001", result)[0] == "pass"
    assert checks_tools.tool_outcome("CSEGetorderstatus=completed", result)[0] == "pass"
