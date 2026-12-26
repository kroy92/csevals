"""The Agents SDK transport, against a fake CopilotClient (agent_fakes.py): its settings, its problem kinds
and what csevals check says about them. No agent is called."""

from pathlib import Path

import aiohttp
import pytest
import replay_transport
from agent_fakes import CONNECTION, DISCOVERED, HELLO, fake_agent
from microsoft_agents.activity import Activity
from microsoft_agents.copilotstudio.client import AgentType, PowerPlatformCloud

from csevals import journeys, transport_sdk, validate_agent, validate_cases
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


def test_settings_follow_agent_toml(monkeypatch):
    monkeypatch.setenv("SDK_TEST_ENVIRONMENT", "environment-1")
    monkeypatch.setenv("SDK_TEST_SCHEMA", "cr123_helper")
    made = transport_sdk.connection_settings(CONNECTION)
    assert made.environment_id == "environment-1" and made.agent_identifier == "cr123_helper"
    assert made.cloud == PowerPlatformCloud.PROD and made.copilot_agent_type == AgentType.PUBLISHED
    assert made.direct_connect_url is None
    assert transport_sdk.token_scope(CONNECTION) == "https://api.powerplatform.com/.default"

    prebuilt = {"cloud": "Gov", "agent_type": "prebuilt", "environment_id": "e", "schema_name": "s"}
    made = transport_sdk.connection_settings(prebuilt)
    assert made.cloud == PowerPlatformCloud.GOV and made.copilot_agent_type == AgentType.PREBUILT
    assert transport_sdk.token_scope(prebuilt) == "https://api.gov.powerplatform.microsoft.us/.default"


def test_a_connection_string_names_the_agent_on_its_own(monkeypatch):
    url = "https://environment-1.environment.api.powerplatform.com/copilotstudio/dataverse-backed"
    url = url + "/authenticated/bots/cr123_helper/conversations?api-version=2022-03-01-preview"
    monkeypatch.setenv("SDK_TEST_CONNECTION", url)
    made = transport_sdk.connection_settings({"connection_url": "env:SDK_TEST_CONNECTION"})
    assert made.direct_connect_url == url
    assert made.environment_id == "" and made.agent_identifier == ""


def test_problems_have_kinds():
    def kind_of(error):
        return transport_sdk.problem_of(error)[0]

    assert kind_of(aiohttp.ClientError("Error sending request: 401")) == "sign-in"
    assert kind_of(aiohttp.ClientError("Error sending request: 403")) == "sign-in"
    assert kind_of(aiohttp.ClientError("Error sending request: 404")) == "not found"
    assert kind_of(aiohttp.ClientError("Error sending request: 405")) == "not found"
    assert kind_of(aiohttp.ClientError("Error sending request: 429")) == "throttled"
    assert kind_of(aiohttp.ClientError("Error sending request: 502")) == "service"
    assert kind_of(aiohttp.ClientError("Error sending request: 400")) == "refused"
    assert kind_of(aiohttp.ClientConnectionError("Cannot connect to host")) == "connection"
    assert kind_of(TimeoutError()) == "timeout"
    # Finding the agent's address gives an error that carries its status itself.
    assert kind_of(aiohttp.ClientResponseError(None, (), status=403)) == "sign-in"


def problems_of_agent(connection, journeys):
    """The problems csevals check finds in a made-up agent with this connection and these journeys."""
    agent = {"name": "helper", "settings": {"schema": 1, "connection": connection}, "journeys": journeys}
    problems = []
    validate_agent.check_agent_file(agent, problems)
    validate_cases.check_journeys(agent, problems)
    return problems


def test_csevals_check_knows_what_the_sdk_transport_cannot_do():
    connection = {"transport": "agents_sdk", "cloud": "Other"}
    journey = {"schema": 1, "step": [{"send": "Create a ticket"}, {"wait_for_text": "Ticket created"}]}
    problems = problems_of_agent(connection, {"ticket": journey})
    other = 'agents/helper/agent.toml [connection]: cloud = "Other" needs custom_cloud'
    assert other + ", the host of its Power Platform API" in problems
    wait = 'agents/helper/journeys/ticket.toml step 2: wait_for_text needs transport = "directline"'
    assert wait + " (the Agents SDK can't wait for a reply without sending)" in problems
