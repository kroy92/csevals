"""Tests for the replay transport, using the quiz recorded from the live agent on 4 November."""

from pathlib import Path

import pytest

from csevals import transport_replay

RECORDING = Path(__file__).resolve().parent / "fixtures" / "recordings" / "quiz_session1_full.json"


def message_texts(replies):
    """The text of each message in a reply."""
    texts = []
    for activity in replies:
        if activity["type"] == "message" and activity.get("text"):
            texts.append(activity["text"])
    return texts


def test_start_gives_the_greeting():
    chat, replies = transport_replay.start(transport_replay.load_recording(RECORDING))
    assert message_texts(replies) == ["Hello, I'm Learning Session Quiz. How can I help?"]
    assert chat["sent"] == []


def test_each_send_gets_the_next_reply():
    chat, replies = transport_replay.start(transport_replay.load_recording(RECORDING))
    replies = transport_replay.send(chat, {"type": "message", "text": "Start assessment"})

    events = []
    card = None
    for activity in replies:
        if activity["type"] == "event":
            events.append(activity["name"])
        if activity["type"] == "message" and activity.get("attachments"):
            card = activity["attachments"][0]["content"]

    assert events == ["DynamicPlanReceived", "DynamicPlanStepTriggered", "DynamicPlanStepBindUpdate"]
    assert card["body"][0]["text"] == "Which session category would you like to explore?"
    assert chat["sent"] == [{"type": "message", "text": "Start assessment"}]


def test_sending_past_the_end_is_an_error():
    chat, replies = transport_replay.start(transport_replay.load_recording(RECORDING))
    for number in range(15):
        transport_replay.send(chat, {"type": "message", "text": "turn " + str(number)})

    with pytest.raises(ValueError) as error:
        transport_replay.send(chat, {"type": "message", "text": "one too many"})
    assert "no more replies" in str(error.value)


def test_replies_are_copies():
    recording = transport_replay.load_recording(RECORDING)
    chat, replies = transport_replay.start(recording)
    replies[0]["type"] = "changed"
    assert recording["turns"][0]["replies"][0]["type"] != "changed"
