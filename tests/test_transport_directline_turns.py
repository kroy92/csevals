"""When a Direct Line turn ends, wait_for_text, and csevals check for Direct Line (fake service, no agent)."""

import pytest
from directline_fakes import fake_service

from csevals import journeys, transport_directline, validate_agent

CONNECTION = {"transport": "directline", "token_endpoint": "env:FAQ_TOKEN_ENDPOINT"}
BY_ENDPOINT = {"method": "directline_token_endpoint"}
GREETING = [[1, "Hello, I'm the FAQ helper."]]


def texts(replies):
    """What each reply says (None for one without text)."""
    said = []
    for reply in replies:
        said.append(reply.get("text"))
    return said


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
