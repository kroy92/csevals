"""The Direct Line transport, against a fake Direct Line service (directline_fakes.py): turns,
wait_for_text, and csevals check for Direct Line. No agent is called."""

import pytest
from directline_fakes import ENVIRONMENT, HOST, REGION_HOST, SECRET, TOKEN_ENDPOINT, fake_service

from csevals import journeys, masking, transport_directline, validate_agent

CONNECTION = {"transport": "directline", "token_endpoint": "env:FAQ_TOKEN_ENDPOINT"}
BY_ENDPOINT = {"method": "directline_token_endpoint"}
BY_SECRET = {"method": "directline_secret", "secret": "env:FAQ_DIRECTLINE_SECRET"}
GREETING = [[1, "Hello, I'm the FAQ helper."]]
REGION_LOOKUP = ENVIRONMENT + "/powervirtualagents/regionalchannelsettings?api-version=2022-03-01-preview"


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
    assert happened["requests"][0][1:3] == [REGION_LOOKUP, {}]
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


def test_a_secret_finds_the_agents_region_through_its_token_endpoint(monkeypatch):
    happened = fake_service(monkeypatch, {"startConversation": GREETING}, {})
    connection = dict(CONNECTION)
    connection["region"] = "auto"
    transport_directline.start(connection, BY_SECRET, "")

    # The token endpoint is only used to find the region: the token is made from the secret, in that region.
    assert happened["requests"][0][0:3] == ["get", REGION_LOOKUP, {}]
    generate = REGION_HOST + "/v3/directline/tokens/generate"
    assert happened["requests"][1][0:3] == ["post", generate, {"Authorization": "Bearer " + SECRET}]
    assert happened["requests"][2][1] == REGION_HOST + "/v3/directline/conversations"
    assert "get token" not in happened["calls"]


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


def start_chat(monkeypatch, replies_to, failures, connection):
    """A chat with a fake agent that greets, then replies as replies_to says. Gives back what happened too."""
    plan = {"startConversation": GREETING}
    for key in replies_to:
        plan[key] = replies_to[key]
    happened = fake_service(monkeypatch, plan, failures)
    chat, greeting = transport_directline.start(connection, BY_ENDPOINT, "")
    return chat, greeting, happened


def test_a_late_reply_to_turn_1_does_not_end_turn_2(monkeypatch):
    replies_to = {"one": [[1, "First answer"], [6, "A late addition"]], "two": [[8, "Second answer"]]}
    chat, greeting, happened = start_chat(monkeypatch, replies_to, {}, CONNECTION)
    first = transport_directline.send(chat, {"type": "message", "text": "one"})
    second = transport_directline.send(chat, {"type": "message", "text": "two"})

    # Turn 1 ended 3 quiet seconds after its answer. The late addition came during turn 2, which still
    # waited for its own answer: the reply whose replyToId is the id of "two".
    assert texts(first) == ["First answer"]
    assert texts(second) == ["A late addition", "Second answer"]


def test_end_of_conversation_ends_a_turn_at_once(monkeypatch):
    goodbye = [[1, "Goodbye!"], [1, {"type": "endOfConversation"}]]
    chat, greeting, happened = start_chat(monkeypatch, {"Bye": goodbye}, {}, CONNECTION)
    replies = transport_directline.send(chat, {"type": "message", "text": "Bye"})
    assert texts(replies) == ["Goodbye!", None]
    assert replies[1]["type"] == "endOfConversation"
    assert happened["now"] == 5  # sent at 4, ended with the first poll, not 3 quiet seconds later

    # Nothing answers our own end of the chat, so that turn is 3 quiet seconds of listening.
    assert transport_directline.send(chat, {"type": "endOfConversation"}) == []
    assert happened["now"] == 5 + 3


def test_each_reply_is_read_once_and_our_own_activities_never(monkeypatch):
    # The third poll comes back from the start, as if the watermark were lost.
    connection = dict(CONNECTION)
    connection["quiet_s"] = 1
    failures = {"get activities 3": "from the start"}
    chat, greeting, happened = start_chat(monkeypatch, {"Hi": [[1, "Hello!"]]}, failures, connection)
    replies = transport_directline.send(chat, {"type": "message", "text": "Hi"})

    assert texts(greeting) == ["Hello, I'm the FAQ helper."]  # not our startConversation event
    assert texts(replies) == ["Hello!"]  # not our "Hi", and not the greeting again
    assert happened["now"] == 4  # with quiet_s = 1, each turn ended one quiet second after its reply
    # An answer with nothing new has no watermark, and the last one is kept.
    polls = []
    for request in happened["requests"]:
        if request[0] == "get" and "/activities" in request[1]:
            polls.append(request[1].split("/activities")[1])
    assert polls == ["", "?watermark=2", "?watermark=2", "?watermark=4"]


def test_a_slow_greeting_is_not_cut_short_by_our_own_event(monkeypatch):
    # Our startConversation event is listed at once; only the agent's own greeting may end the first turn.
    fake_service(monkeypatch, {"startConversation": [[5, "Hello, after a while."]]}, {})
    chat, greeting = transport_directline.start(CONNECTION, BY_ENDPOINT, "")
    assert texts(greeting) == ["Hello, after a while."]


def test_a_turn_without_an_answer_stops_at_its_timeout(monkeypatch):
    chat, greeting, happened = start_chat(monkeypatch, {}, {}, CONNECTION)
    with pytest.raises(RuntimeError, match="^timeout: the agent did not finish its reply in time$"):
        transport_directline.send(chat, {"type": "message", "text": "Anyone there?"}, 5)
    assert happened["now"] == 4 + 5  # the step's timeout_s, counted from the send

    # An agent without a greeting says nothing: its chat starts with an empty greeting after turn_timeout_s.
    connection = dict(CONNECTION)
    connection["turn_timeout_s"] = 10
    happened = fake_service(monkeypatch, {}, {})
    chat, greeting = transport_directline.start(connection, BY_ENDPOINT, "")
    assert greeting == []
    assert happened["now"] == 10


def test_a_journey_waits_for_a_later_reply(monkeypatch):
    replies_to = {"Open a ticket": [[1, "Working on it."], [10, "Your ticket is READY."]]}
    chat, greeting, happened = start_chat(monkeypatch, replies_to, {}, CONNECTION)
    steps = [{"send": "Open a ticket"}, {"wait_for_text": "is ready", "timeout_s": 30}]
    steps.append({"wait_for_text": "Anything else?", "timeout_s": 5})
    result = journeys.run_journey({"step": steps}, {}, transport_directline, chat, greeting, 1)

    assert texts(result["turns"][1]["replies"]) == ["Working on it."]
    assert texts(result["turns"][2]["replies"]) == ["Your ticket is READY."]  # in any letter case
    # The first wait ended 3 quiet seconds after the reply came (at 14 seconds), not at its timeout. The
    # second heard nothing for 5 seconds, so its step failed: the agent's fault, not a transport problem.
    assert happened["now"] == 22
    assert result["status"] == "failed"
    assert result["reason"] == "step 3 (wait_for_text): no reply said 'Anything else?' while waiting"


def test_csevals_check_names_what_direct_line_needs():
    user = {"method": "user_device_code", "tenant_id": "env:T", "client_id": "env:C", "user": "env:U"}
    right = {"transport": "directline", "token_endpoint": "env:E", "region": "auto", "quiet_s": 2}
    agents = [
        [{"transport": "directline"}, {"method": "directline_token_endpoint"}],
        [{"transport": "directline", "region": "auto"}, {"method": "directline_secret"}],
        [{"transport": "directline"}, user],
        [{"transport": "agents_sdk"}, {"method": "directline_secret", "secret": "env:S"}],
        [right, {"method": "directline_token_endpoint"}],
    ]
    problems = []
    for connection, auth in agents:
        settings = {"schema": 1, "connection": connection, "auth": auth}
        validate_agent.check_agent_file({"name": "faq", "settings": settings}, problems)
    where = "agents/faq/agent.toml: "
    assert problems == [
        where + "method directline_token_endpoint needs token_endpoint in [connection]",
        "agents/faq/agent.toml [auth]: directline_secret needs secret",
        where + 'region = "auto" needs token_endpoint in [connection]',
        where + "transport directline needs method directline_token_endpoint or directline_secret",
        where + 'method directline_secret needs transport = "directline"',
    ]  # the last agent has everything it needs
