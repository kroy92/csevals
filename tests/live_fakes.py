"""Stand-ins for a live run, so csevals run --live can be tested without an agent, a judge or Dataverse.

The agent is the Agents SDK's CopilotClient answering with a recorded chat: whatever the journey sends gets
the next recorded turn's replies. The judge's scoring and Dataverse's sign-in are made up too.
"""

import asyncio
from types import SimpleNamespace

import aiohttp
import requests
from azure.core.exceptions import ClientAuthenticationError
from microsoft_agents.activity import Activity
from run_helpers import QUIZ_VALUES

from csevals import credentials, journey_steps, preflight, scoring, transport_sdk

# Where the preflight asks the quiz example's judge for its list of models.
MODELS = QUIZ_VALUES["JUDGE_FOUNDRY_URL"] + "/openai/v1/models"

SCORE = {"name": "Dynamic quiz conversation [Conversational GEval]", "score": 1.0, "threshold": 0.75}
SCORE["passed"] = True
SCORE["reason"] = "The quiz went as planned."
SCORE["judge"] = "made-up judge"
SCORE["error"] = None
SCORE["invalid"] = False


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
            await fail_if_asked(failures, "start")
            for reply in recording["turns"][0]["replies"]:
                yield Activity.model_validate(reply)

        async def send_activity(activity):
            happened["sent"].append(activity.model_dump(mode="json", by_alias=True, exclude_none=True))
            place["turn"] = place["turn"] + 1
            await fail_if_asked(failures, "send " + str(place["turn"]))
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


async def fail_if_asked(failures, call):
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


def fake_judging(monkeypatch):
    """Score every chat with SCORE instead of asking the judge. Gives back the judges it was given."""
    judges_given = []

    def score_chat(agent, case, chat, judge):
        judges_given.append(judge)
        return [dict(SCORE)]

    monkeypatch.setattr(scoring, "score_chat", score_chat)
    return judges_given


def working_credential(table):
    """A stand-in for credentials.credential_for: its credential gives the token "token-1"."""

    def get_token(scope):
        return SimpleNamespace(token="token-1")

    return SimpleNamespace(get_token=get_token)


def refused_credential(table):
    """A stand-in for credentials.credential_for: its credential is refused, as Entra ID refuses one."""

    def get_token(scope):
        raise ClientAuthenticationError("AADSTS7000215: Invalid client secret provided.\nTrace ID: made-up")

    return SimpleNamespace(get_token=get_token)


def fake_azure_sign_in(monkeypatch):
    """Every azure-identity credential (the judge's and Dataverse's) gives the token "token-1"."""
    monkeypatch.setattr(credentials, "credential_for", working_credential)


def fake_judge_service(monkeypatch, status, text):
    """The judge's service answers the preflight's request for its models with this status and text, or
    can't be reached when status is None. Gives back the requests it got, as [address, headers]."""
    asked = []

    def get(url, headers, timeout):
        asked.append([url, headers])
        if status is None:
            raise requests.ConnectionError("made-up: the network is down")
        return SimpleNamespace(status_code=status, text=text)

    fake_requests = SimpleNamespace(get=get, RequestException=requests.RequestException)
    monkeypatch.setattr(preflight, "requests", fake_requests)
    return asked
