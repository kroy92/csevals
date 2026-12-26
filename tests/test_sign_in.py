"""Sign-in cards answered in a journey (sign_in.py), over the fake Direct Line service and over a stand-in
for the Agents SDK transport. No agent is called."""

from types import SimpleNamespace

import requests
from directline_fakes import AGENT
from sign_in_fakes import (
    ANSWER,
    QUESTION,
    SAS_URL,
    SIGN_IN_BUTTON,
    SSO,
    SSO_CARD,
    chat_with,
    oauth_card,
    posted_activities,
    run_steps,
    texts,
)

from csevals import journeys, masking, sign_in


def test_an_sso_card_is_answered_with_the_token_exchange_invoke(monkeypatch):
    replies_to = {QUESTION: [[1, SSO_CARD]], "signin/tokenExchange": [[1, ANSWER]]}
    chat, greeting, happened = chat_with(monkeypatch, replies_to, {}, SSO)
    result = run_steps(chat, greeting, [{"send": QUESTION}, {"sign_in": "sso"}])

    assert result["status"] == "done"
    assert result["turns"][2]["note"] == "sign in with SSO"
    assert texts(result["turns"][2]["replies"]) == [ANSWER]  # the agent went on, with no card to show
    value = {"id": "exchange-1", "connectionName": "EntraID", "token": "made-up-sso-token"}
    invoke = {"type": "invoke", "name": "signin/tokenExchange", "value": value}
    invoke["from"] = {"id": chat["user_id"]}
    assert posted_activities(happened)[2] == invoke


def test_after_the_exchange_the_agent_may_go_on_with_its_greeting(monkeypatch):
    # Seen live with CSE-Secure: the agent's next message answers the chat's start, not the invoke.
    greeting = {"type": "message", "text": "Hello, I'm CSE-Secure.", "replyToId": "the-start-event"}
    replies_to = {"startConversation": [[1, SSO_CARD]], "signin/tokenExchange": [[2, greeting]]}
    chat, greeting_replies, happened = chat_with(monkeypatch, replies_to, {}, SSO)
    result = run_steps(chat, greeting_replies, [{"sign_in": "sso"}])
    assert result["status"] == "done"
    assert texts(result["turns"][1]["replies"]) == ["Hello, I'm CSE-Secure."]


def test_sso_sends_no_token_to_another_address(monkeypatch):
    card = oauth_card({"tokenExchangeResource": {"id": "exchange-1", "uri": "api://someone-else/scope"}})
    chat, greeting, happened = chat_with(monkeypatch, {QUESTION: [[1, card]]}, {}, SSO)
    result = run_steps(chat, greeting, [{"send": QUESTION}, {"sign_in": "sso"}])

    assert result["status"] == "error"  # the setup needs fixing; it is not the agent failing
    message = "sign-in: the card asks for a token to another address than [auth] sso_scope"
    assert result["reason"] == "step 2 (sign_in): " + message + ", so csevals sends none"
    assert len(posted_activities(happened)) == 2  # startConversation and the question only


def test_a_failed_token_exchange_is_an_error(monkeypatch):
    # The third post is the invoke: the agent answers it with 412, as when the exchange does not work.
    failures = {"post activities 3": 412}
    chat, greeting, happened = chat_with(monkeypatch, {QUESTION: [[1, SSO_CARD]]}, failures, SSO)
    result = run_steps(chat, greeting, [{"send": QUESTION}, {"sign_in": "sso"}])

    assert result["status"] == "error"
    start = "step 2 (sign_in): sign-in: the SSO token exchange did not work: refused: the service refused"
    assert result["reason"].startswith(start + " the request (412)")


def test_a_sign_in_step_needs_a_sign_in_card_that_offers_sso(monkeypatch):
    chat, greeting, happened = chat_with(monkeypatch, {QUESTION: [[1, "I can't help with that."]]}, {}, SSO)
    result = run_steps(chat, greeting, [{"send": QUESTION}, {"sign_in": "sso"}])
    assert result["status"] == "failed"
    assert result["reason"] == "step 2 (sign_in): expected a sign-in card in the reply, but there was none"

    chat, greeting, happened = chat_with(monkeypatch, {QUESTION: [[1, oauth_card({})]]}, {}, SSO)
    result = run_steps(chat, greeting, [{"send": QUESTION}, {"sign_in": "sso"}])
    assert result["status"] == "failed"
    reason = "step 2 (sign_in): the sign-in card has no tokenExchangeResource, so SSO can't answer it"
    assert result["reason"] == reason


def test_token_post_sends_the_token_to_the_cards_secure_address(monkeypatch):
    card = oauth_card({"tokenPostResource": {"sasUrl": SAS_URL}})
    prepared = {"mode": "token_post", "token": "made-up-provider-token", "scope": ""}
    chat, greeting, happened = chat_with(monkeypatch, {QUESTION: [[1, card]]}, {}, prepared)
    posted = []

    def post(url, json, timeout):
        posted.append([url, json])
        # Like Copilot Studio: with the token, the agent goes on and answers.
        happened["waiting"].append([happened["now"] + 1, {"type": "message", "from": AGENT, "text": ANSWER}])
        return SimpleNamespace(status_code=200)

    fake_requests = SimpleNamespace(post=post, RequestException=requests.RequestException)
    monkeypatch.setattr(sign_in, "requests", fake_requests)
    result = run_steps(chat, greeting, [{"send": QUESTION}, {"sign_in": "token_post"}])

    assert result["status"] == "done"
    assert posted == [[SAS_URL, {"token": "made-up-provider-token"}]]
    assert result["turns"][2]["note"] == "post the sign-in token"
    assert texts(result["turns"][2]["replies"]) == [ANSWER]
    # The secure address is a secret: it is dropped from everything saved.
    saved = masking.mask_data(result["turns"][1]["replies"])
    assert saved[0]["attachments"][0]["content"]["tokenPostResource"] == {}


def keyboard(monkeypatch, person_there, typed):
    """Pretend that a person is at the keyboard (or not), and what they type."""

    def isatty():
        return person_there

    def type_in(prompt):
        print(prompt)
        return typed

    monkeypatch.setattr(sign_in, "sys", SimpleNamespace(stdin=SimpleNamespace(isatty=isatty)))
    monkeypatch.setattr("builtins.input", type_in)


def test_manual_sign_in_refuses_to_run_unattended(monkeypatch):
    # A pipeline, a parallel worker or pytest's captured input: there is no keyboard.
    keyboard(monkeypatch, False, "")
    prepared = {"mode": "manual", "token": "", "scope": ""}
    chat, greeting, happened = chat_with(monkeypatch, {QUESTION: [[1, oauth_card({})]]}, {}, prepared)
    result = run_steps(chat, greeting, [{"send": QUESTION}, {"sign_in": "manual"}])

    assert result["status"] == "error"
    message = "sign-in: manual sign-in needs a person at the keyboard, so it can't run unattended"
    assert result["reason"] == "step 2 (sign_in): " + message
    assert len(posted_activities(happened)) == 2  # nothing was sent for the sign-in


def test_manual_sign_in_sends_the_code_a_person_types(monkeypatch, capsys):
    keyboard(monkeypatch, True, " 123456 ")
    prepared = {"mode": "manual", "token": "", "scope": ""}
    replies_to = {QUESTION: [[1, oauth_card({})]], "123456": [[1, ANSWER]]}
    chat, greeting, happened = chat_with(monkeypatch, replies_to, {}, prepared)
    result = run_steps(chat, greeting, [{"send": QUESTION}, {"sign_in": "manual"}])

    assert result["status"] == "done"
    assert "Sign in as the agent's test user: " + SIGN_IN_BUTTON["value"] in capsys.readouterr().out
    assert result["turns"][2]["sent"] == {"type": "message", "text": "123456"}
    assert texts(result["turns"][2]["replies"]) == [ANSWER]
    assert masking.mask_text("code 123456") == "code <validation code>"  # never saved or printed again


def sdk_journey(replies_to):
    """Run the SSO journey over a stand-in for the Agents SDK transport, whose agent replies as replies_to
    says (by the text of a message or the name of an invoke)."""

    def send(chat, activity, timeout_s=None):
        return replies_to[activity.get("text", activity.get("name"))]

    steps = [{"send": QUESTION}, {"sign_in": "sso"}]
    return journeys.run_journey({"step": steps}, {}, SimpleNamespace(send=send), {"sign_in": SSO}, [], 1)


def test_the_agent_answers_the_exchange_with_an_invoke_response():
    accepted = {"type": "invokeResponse", "value": {"status": 200}}
    answer = {"type": "message", "text": ANSWER}
    result = sdk_journey({QUESTION: [SSO_CARD], "signin/tokenExchange": [accepted, answer]})
    assert result["status"] == "done"
    assert result["turns"][2]["note"] == "sign in with SSO"
    assert result["turns"][2]["replies"][1]["text"] == ANSWER


def test_a_refused_exchange_is_an_error_with_the_agents_words():
    # These are the agent's own words when it can't exchange the token (as with federated credentials).
    detail = "The bot is unable to exchange token. Proceed with regular login."
    refused = {"type": "invokeResponse", "value": {"status": 412, "body": {"failureDetail": detail}}}
    result = sdk_journey({QUESTION: [SSO_CARD], "signin/tokenExchange": [refused]})
    assert result["status"] == "error"
    assert result["problem"] == "sign-in"
    message = "sign-in: the SSO token exchange did not work: the agent answered 412: " + detail
    assert result["reason"] == "step 2 (sign_in): " + message


def test_only_if_asked_lets_a_chat_that_is_already_signed_in_go_on():
    # Seen live with CSE-Secure: the agent remembers the test user's own sign-in, so a later chat has no card.
    sent = []

    def send(chat, activity, timeout_s=None):
        sent.append(activity)
        return [{"type": "message", "text": "Signed in: yes"}]

    greeting = [{"type": "message", "text": "Hello, I'm CSE-Secure. How can I help?"}]
    steps = [
        {"sign_in": "sso", "only_if_asked": True},
        {"send": "Am I signed in?", "expect_text": "Signed in: yes"},
    ]
    transport = SimpleNamespace(send=send)
    result = journeys.run_journey({"step": steps}, {}, transport, {"sign_in": SSO}, greeting, 1)
    assert result["status"] == "done"
    assert sent == [{"type": "message", "text": "Am I signed in?"}]  # no token was sent

    # Without only_if_asked, a missing card fails the step.
    result = journeys.run_journey(
        {"step": [{"sign_in": "sso"}]}, {}, transport, {"sign_in": SSO}, greeting, 1
    )
    assert result["status"] == "failed"
