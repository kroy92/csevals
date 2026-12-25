"""A sign-in card answered by SSO over the Agents SDK (sign_in.py), with a stand-in for the SDK transport:
an agent set to "Authenticate manually" sends its sign-in card there too. No agent is called."""

from types import SimpleNamespace

from sign_in_fakes import ANSWER, QUESTION, SSO, SSO_CARD

from csevals import journeys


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
