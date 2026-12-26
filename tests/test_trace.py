"""Tests for trace.py and timeline.py on the recorded quiz (the proof of concept's lesson 3)."""

from pathlib import Path

import replay_transport

from csevals import journeys, project, timeline, trace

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
