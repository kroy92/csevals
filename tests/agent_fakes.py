"""Stand-ins for the agent, so no test calls one: the Agents SDK's CopilotClient (fake_agent), the same client
playing a recorded chat (recorded_agent: whatever a journey sends gets the next recorded turn's replies), and
a clock for message pacing that never really waits. (The fake Direct Line service is in directline_fakes.py,
and the replay transport in replay_transport.py.)

The fake client behaves like the real one where it matters: replies come as an asynchronous stream, and a chat
writes the address it "discovers" into the settings it was given. A test can make any call fail, like the
third message sent.
"""

import asyncio
from types import SimpleNamespace

import aiohttp
from microsoft_agents.activity import Activity

from csevals import journey_steps, transport_sdk

CONNECTION = {"transport": "agents_sdk", "cloud": "Prod", "agent_type": "published", "turn_timeout_s": 30}
CONNECTION["environment_id"] = "env:SDK_TEST_ENVIRONMENT"
CONNECTION["schema_name"] = "env:SDK_TEST_SCHEMA"
DISCOVERED = "https://discovered.example/copilotstudio/conversations"
HELLO = {"type": "message", "text": "Hello, I'm the HR helper.", "conversation": {"id": "conversation-1"}}


def fake_agent(monkeypatch, failures, greeting):
    """Use a fake client. failures maps calls to errors, like {"send 3": error}. Gives back what happened."""
    happened = {"clients": [], "calls": [], "requests": [], "sent": []}

    def make_client(settings, token):
        # address_at_start is the address a chat began with: a shared settings object would carry one over.
        fake = SimpleNamespace(settings=settings, address_at_start=settings.direct_connect_url, token=token)
        fake._current_conversation_id = ""

        # The real client's replies come as an asynchronous stream, so these two are async generators too.
        async def start_conversation_with_request(request):
            happened["calls"].append("start")
            happened["requests"].append(request)
            fail_if_asked(happened, failures, "start")
            # Like the real client: the address it discovers is written into the settings it was given.
            if settings.direct_connect_url is None:
                settings.direct_connect_url = DISCOVERED
            fake._current_conversation_id = "conversation-1"
            for reply in greeting:
                yield Activity.model_validate(reply)

        async def send_activity(activity):
            happened["calls"].append("send")
            happened["sent"].append(activity.model_dump(mode="json", by_alias=True, exclude_none=True))
            fail_if_asked(happened, failures, "send")
            if activity.text == "slow":
                await asyncio.sleep(5)
            reply = {"type": "message", "text": "You said " + str(activity.text)}
            reply["conversation"] = {"id": "conversation-1"}
            yield Activity.model_validate(reply)

        fake.start_conversation_with_request = start_conversation_with_request
        fake.send_activity = send_activity
        happened["clients"].append(fake)
        return fake

    monkeypatch.setenv("SDK_TEST_ENVIRONMENT", "environment-1")
    monkeypatch.setenv("SDK_TEST_SCHEMA", "cr123_helper")
    monkeypatch.setattr(transport_sdk, "CopilotClient", make_client)
    monkeypatch.setattr(transport_sdk, "OPEN_PAUSES_S", [0, 0])  # no real waiting between tries
    return happened


def fail_if_asked(happened, failures, kind):
    """Raise the error failures holds for this call, like failures["send 3"] on the third send."""
    count = 0
    for call in happened["calls"]:
        if call == kind:
            count = count + 1
    label = kind + " " + str(count)
    if label in failures:
        raise failures[label]


def recorded_agent(monkeypatch, recording, failures):
    """Use a fake client that plays the recording. failures maps a call to the status it fails with, like
    {"start": 401} or {"send 3": 503}. Gives back the tokens it got and what it was sent."""
    happened = {"tokens": [], "sent": []}

    def make_client(settings, token):
        happened["tokens"].append(token)
        client = SimpleNamespace(_current_conversation_id="conversation-1")
        place = {"turn": 0}

        # The real client's replies come as an asynchronous stream, so these are async generators too.
        async def start_conversation_with_request(request):
            await recorded_failure(failures, "start")
            for reply in recording["turns"][0]["replies"]:
                yield Activity.model_validate(reply)

        async def send_activity(activity):
            happened["sent"].append(activity.model_dump(mode="json", by_alias=True, exclude_none=True))
            place["turn"] = place["turn"] + 1
            await recorded_failure(failures, "send " + str(place["turn"]))
            for reply in recording["turns"][place["turn"]]["replies"]:
                yield Activity.model_validate(reply)

        client.start_conversation_with_request = start_conversation_with_request
        client.send_activity = send_activity
        return client

    def powerplatform_scope(connection):
        return "https://api.powerplatform.com/.default"

    monkeypatch.setattr(transport_sdk, "CopilotClient", make_client)
    monkeypatch.setattr(transport_sdk, "token_scope", powerplatform_scope)
    return happened


async def recorded_failure(failures, call):
    """Fail this call when failures names it: an HTTP status fails as the real client does, with the status
    at the end of its message; "slow" gives no answer for a minute, so the turn's timeout has to stop it."""
    if call not in failures:
        return
    if failures[call] == "slow":
        await asyncio.sleep(60)
    else:
        raise aiohttp.ClientError("Error sending request: " + str(failures[call]))


def no_waiting(monkeypatch):
    """Message pacing (journey_steps.py) uses a made-up clock that moves only when pacing waits, so nobody
    really sleeps. Gives back the clock: {"now": seconds, "waited": [each wait in seconds]}."""
    clock = {"now": 0, "waited": []}

    def monotonic():
        return clock["now"]

    def sleep(seconds):
        clock["waited"].append(seconds)
        clock["now"] = clock["now"] + seconds

    monkeypatch.setattr(journey_steps, "time", SimpleNamespace(monotonic=monotonic, sleep=sleep))
    return clock
