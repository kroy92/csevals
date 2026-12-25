"""The Direct Line transport, against a fake Direct Line service (directline_fakes.py): no agent is called."""

import pytest
from directline_fakes import ENVIRONMENT, HOST, REGION_HOST, SECRET, TOKEN_ENDPOINT, fake_service

from csevals import masking, transport_directline

CONNECTION = {"transport": "directline", "token_endpoint": "env:FAQ_TOKEN_ENDPOINT"}
BY_ENDPOINT = {"method": "directline_token_endpoint"}
BY_SECRET = {"method": "directline_secret", "secret": "env:FAQ_DIRECTLINE_SECRET"}
GREETING = [[1, "Hello, I'm the FAQ helper."]]


def texts(replies):
    """What each reply says (None for one without text)."""
    said = []
    for reply in replies:
        said.append(reply.get("text"))
    return said


def test_a_chat_through_the_token_endpoint_in_the_agents_region(monkeypatch):
    plan = {"startConversation": GREETING, "Hi": [[1, "Hello!"], [2, "How can I help?"]]}
    happened = fake_service(monkeypatch, plan, {})
    connection = dict(CONNECTION)
    connection["region"] = "auto"
    chat, greeting = transport_directline.start(connection, BY_ENDPOINT, "")
    replies = transport_directline.send(chat, {"type": "message", "text": "Hi"})

    assert texts(greeting) == ["Hello, I'm the FAQ helper."]
    assert texts(replies) == ["Hello!", "How can I help?"]  # our own "Hi" is not among them
    assert [replies[0]["received_ms"], replies[1]["received_ms"]] == [1000, 2000]
    assert happened["now"] == 9  # the turn began at 4 and ended 3 quiet seconds after the last reply
    # The region is looked up in the token endpoint's environment, and the token endpoint gets no token.
    region = ENVIRONMENT + "/powervirtualagents/regionalchannelsettings?api-version=2022-03-01-preview"
    assert happened["requests"][0][1:3] == [region, {}]
    assert happened["requests"][1][1:3] == [TOKEN_ENDPOINT, {}]
    assert happened["requests"][2][1] == REGION_HOST + "/v3/directline/conversations"
    # A region named in agent.toml is used as it is.
    named = transport_directline.host_of({"region": "india.directline.botframework.com"}, "")
    assert named == "https://india.directline.botframework.com"


def test_a_secret_is_swapped_for_a_token_and_hidden(monkeypatch):
    happened = fake_service(monkeypatch, {"startConversation": GREETING}, {})
    chat, greeting = transport_directline.start({"transport": "directline"}, BY_SECRET, "fr-FR")

    generate, opened, sent = happened["requests"][0], happened["requests"][1], happened["requests"][2]
    assert generate[1:3] == [HOST + "/v3/directline/tokens/generate", {"Authorization": "Bearer " + SECRET}]
    assert opened[2] == {"Authorization": "Bearer made-up-token-1"}  # the secret is sent once only
    # Every activity goes as the chat's own test user, in the case's locale. The next chat is a new user,
    # because an agent remembers a sign-in per user.
    assert sent[3]["from"] == {"id": chat["user_id"]}
    assert chat["user_id"].startswith("dl_csevals_")
    assert sent[3]["locale"] == "fr-FR"
    fake_service(monkeypatch, {"startConversation": GREETING}, {})
    next_chat, greeting = transport_directline.start({"transport": "directline"}, BY_SECRET, "")
    assert next_chat["user_id"] != chat["user_id"]
    # The secret, the token and the conversation id never show in anything printed or saved.
    shown = masking.mask_text(SECRET + " made-up-token-1 conversation-1")
    assert shown == "<secret> <token> <conversation>"


def test_a_poll_is_tried_again_after_429_or_a_lost_connection(monkeypatch):
    failures = {"get activities 1": 429, "get activities 2": "no connection"}
    happened = fake_service(monkeypatch, {"startConversation": GREETING}, failures)
    chat, greeting = transport_directline.start(CONNECTION, BY_ENDPOINT, "")

    assert texts(greeting) == ["Hello, I'm the FAQ helper."]
    # A second before the poll, then the 5 seconds the 429's Retry-After asked for, then 2 seconds after the
    # lost connection. The third try worked, and the agent was then quiet for 3 seconds.
    assert happened["sleeps"] == [1, 5, 2, 1, 1, 1]
    assert greeting[0]["received_ms"] == 8000

    # Four passing problems in a row: csevals gives up.
    failures = {}
    for number in [1, 2, 3, 4]:
        failures["get activities " + str(number)] = 503
    fake_service(monkeypatch, {"startConversation": GREETING}, failures)
    with pytest.raises(RuntimeError, match=r"^service: the service failed \(503\): "):
        transport_directline.start(CONNECTION, BY_ENDPOINT, "")

    # A 404 won't pass by waiting, so it is not tried again.
    happened = fake_service(monkeypatch, {"startConversation": GREETING}, {"get activities 1": 404})
    with pytest.raises(RuntimeError, match=r"^not found: no agent answers at this address \(404\)"):
        transport_directline.start(CONNECTION, BY_ENDPOINT, "")
    assert happened["calls"].count("get activities") == 1


def test_a_send_that_fails_is_not_sent_again(monkeypatch):
    plan = {"startConversation": GREETING, "one": [[1, "First answer"]]}
    happened = fake_service(monkeypatch, plan, {"post activities 3": 500})
    chat, greeting = transport_directline.start(CONNECTION, BY_ENDPOINT, "")
    transport_directline.send(chat, {"type": "message", "text": "one"})
    with pytest.raises(RuntimeError) as caught:
        transport_directline.send(chat, {"type": "message", "text": "two"})

    assert str(caught.value) == 'service: the service failed (500): {"error": {"code": "MadeUp"}}'
    # startConversation, "one", and "two" once: the service may have acted on it, so it is never sent again.
    assert happened["calls"].count("post activities") == 3
    assert happened["requests"][-1][1] == HOST + "/v3/directline/conversations/conversation-1/activities"


def test_the_token_is_refreshed_before_it_expires(monkeypatch):
    # Tokens last 60 seconds here and the agent takes 70 seconds to answer, so the chat outlives two tokens.
    # The fake service refuses an expired token, and none was refused.
    plan = {"startConversation": GREETING, "A slow question": [[70, "A slow answer"]]}
    happened = fake_service(monkeypatch, plan, {})
    happened["expires_in"] = 60
    chat, greeting = transport_directline.start(CONNECTION, BY_ENDPOINT, "")
    replies = transport_directline.send(chat, {"type": "message", "text": "A slow question"})

    assert texts(replies) == ["A slow answer"]
    # Each token was refreshed when half its life was over (at 30 and 60 seconds), while it still worked.
    assert happened["calls"].count("post refresh") == 2
    assert happened["requests"][-1][2] == {"Authorization": "Bearer made-up-token-3"}
