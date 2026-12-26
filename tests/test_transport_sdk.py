"""The Agents SDK transport, against a fake CopilotClient (sdk_fakes.py): no agent is called."""

from pathlib import Path

import aiohttp
import pytest
import replay_transport
from microsoft_agents.activity import Activity
from sdk_fakes import CONNECTION, DISCOVERED, HELLO, fake_agent

from csevals import journeys, transport_sdk
from csevals.trace import build_trace

RECORDING = Path(__file__).resolve().parent / "fixtures" / "recordings" / "quiz_session1_full.json"
SERVICE_FAILED = aiohttp.ClientError("Error sending request: 503")
TOO_MANY = aiohttp.ClientError("Error sending request: 429")
REFUSED = aiohttp.ClientError("Error sending request: 401")


def test_two_chats_never_share_settings_or_an_address(monkeypatch):
    happened = fake_agent(monkeypatch, {}, [HELLO])
    transport_sdk.start(CONNECTION, "token-1", "")
    transport_sdk.start(CONNECTION, "token-1", "")

    first, second = happened["clients"]
    assert first.settings is not second.settings
    # The client wrote the address it found into the first chat's settings, and none was carried over.
    assert first.settings.direct_connect_url == DISCOVERED
    assert second.address_at_start is None


def test_replies_are_dictionaries_with_received_ms(monkeypatch):
    happened = fake_agent(monkeypatch, {}, [HELLO])
    chat, greeting = transport_sdk.start(CONNECTION, "token-1", "")
    replies = transport_sdk.send(chat, {"type": "message", "text": "How many leave days?"})

    assert greeting[0]["text"] == "Hello, I'm the HR helper."
    assert replies[0]["text"] == "You said How many leave days?"
    assert replies[0]["received_ms"] >= 0
    assert happened["sent"][0]["conversation"] == {"id": "conversation-1"}  # the chat's own conversation
    card = {"type": "message", "value": {"actionSubmitId": "Continue", "categoryName": "Leadership"}}
    transport_sdk.send(chat, card)
    assert happened["sent"][1]["value"] == card["value"]


def test_an_error_on_turn_3_is_not_sent_again(monkeypatch):
    happened = fake_agent(monkeypatch, {"send 3": SERVICE_FAILED}, [HELLO])
    chat, greeting = transport_sdk.start(CONNECTION, "token-1", "")
    transport_sdk.send(chat, {"type": "message", "text": "one"})
    transport_sdk.send(chat, {"type": "message", "text": "two"})
    with pytest.raises(RuntimeError) as caught:
        transport_sdk.send(chat, {"type": "message", "text": "three"})

    assert str(caught.value) == "service: the service failed (503)"
    assert happened["calls"] == ["start", "send", "send", "send"]  # turn 3 was sent once, never again


def test_only_opening_a_chat_is_tried_again(monkeypatch):
    happened = fake_agent(monkeypatch, {"start 1": SERVICE_FAILED, "start 2": TOO_MANY}, [HELLO])
    chat, greeting = transport_sdk.start(CONNECTION, "token-1", "")
    assert happened["calls"] == ["start", "start", "start"]
    assert chat["conversation_id"] == "conversation-1"

    # A refused sign-in won't pass by waiting, so it is not tried again.
    happened = fake_agent(monkeypatch, {"start 1": REFUSED}, [HELLO])
    with pytest.raises(RuntimeError, match=r"^sign-in: the agent refused the sign-in \(401\)"):
        transport_sdk.start(CONNECTION, "token-1", "")
    assert happened["calls"] == ["start"]

    # Three passing problems in a row: csevals gives up after the third try.
    failures = {"start 1": TOO_MANY, "start 2": TOO_MANY, "start 3": TOO_MANY}
    fake_agent(monkeypatch, failures, [HELLO])
    with pytest.raises(RuntimeError, match=r"\(opening the chat, try 3\)$"):
        transport_sdk.start(CONNECTION, "token-1", "")


def test_a_turn_that_runs_too_long_stops(monkeypatch):
    fake_agent(monkeypatch, {}, [HELLO])
    chat, greeting = transport_sdk.start(CONNECTION, "token-1", "")
    with pytest.raises(RuntimeError, match="^timeout: the agent did not finish its reply in time$"):
        transport_sdk.send(chat, {"type": "message", "text": "slow"}, 0.05)


def test_the_case_locale_goes_with_opening_the_chat(monkeypatch):
    happened = fake_agent(monkeypatch, {}, [HELLO])
    transport_sdk.start(CONNECTION, "token-1", "fr-FR")
    transport_sdk.start(CONNECTION, "token-1", "")
    # What the client sends (it leaves out what was not set, so the greeting switch must be set every time).
    sent = []
    for request in happened["requests"]:
        sent.append(request.model_dump(mode="json", by_alias=True, exclude_unset=True))
    assert sent[0] == {"locale": "fr-FR", "emitStartConversationEvent": True}
    assert sent[1] == {"emitStartConversationEvent": True}


def test_without_a_greeting_the_conversation_id_comes_from_the_client(monkeypatch):
    fake_agent(monkeypatch, {}, [])
    chat, greeting = transport_sdk.start(CONNECTION, "token-1", "")
    assert greeting == []
    assert chat["conversation_id"] == "conversation-1"


def test_the_sdks_activities_make_the_same_trace_as_the_recording():
    # The lesson 3 quiz recording holds real activities. Turned into SDK Activities and back, as the transport
    # does, they must give the very same trace, so live chats and recordings are read the same way.
    recording = replay_transport.load_recording(RECORDING)
    turns = []
    for turn in recording["turns"]:
        replies = []
        for reply in turn["replies"]:
            replies.append(transport_sdk.as_dictionary(Activity.model_validate(reply)))
        turns.append({"note": turn["note"], "replies": replies})
    assert build_trace(turns) == build_trace(recording["turns"])


def test_a_journey_reports_a_transport_problem_as_an_error(monkeypatch):
    fake_agent(monkeypatch, {"send 2": REFUSED}, [HELLO])
    chat, greeting = transport_sdk.start(CONNECTION, "token-1", "")
    journey = {"step": [{"send": "Hi"}, {"send": "How many leave days?"}]}
    result = journeys.run_journey(journey, {}, transport_sdk, chat, greeting, 1)

    assert result["status"] == "error"  # not the agent failing a step
    assert result["reason"].startswith("step 2 (send): sign-in: the agent refused the sign-in (401)")
    assert len(result["turns"]) == 2  # the greeting and step 1 are kept
