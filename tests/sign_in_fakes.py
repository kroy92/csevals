"""Made-up sign-in cards and a fake Direct Line chat that sends them, for the sign_in step's tests."""

from directline_fakes import fake_service

from csevals import journeys, transport_directline

CONNECTION = {"transport": "directline", "token_endpoint": "env:FAQ_TOKEN_ENDPOINT"}
BY_ENDPOINT = {"method": "directline_token_endpoint"}
SCOPE = "api://auth-app-1/sso"  # the agent's Token exchange URL
SSO = {"mode": "sso", "token": "made-up-sso-token", "scope": SCOPE}
QUESTION = "How many leave days do I have?"
ANSWER = "You have 12 days of leave."
SIGN_IN_BUTTON = {"type": "signin", "title": "Sign in", "value": "https://token.example/signin?code=made-up"}
SAS_URL = "https://token.example/api/post?sig=made-up-secret"


def oauth_card(more):
    """A reply with an OAuth card, as an agent set to "Authenticate manually" sends it, plus more content."""
    content = {"text": "Please sign in", "connectionName": "EntraID", "buttons": [SIGN_IN_BUTTON]}
    for key in more:
        content[key] = more[key]
    attachment = {"contentType": "application/vnd.microsoft.card.oauth", "content": content}
    return {"type": "message", "attachments": [attachment]}


SSO_CARD = oauth_card({"tokenExchangeResource": {"id": "exchange-1", "uri": SCOPE}})


def chat_with(monkeypatch, replies_to, failures, prepared):
    """A Direct Line chat with a fake agent that replies as replies_to says, prepared for sign-in steps."""
    plan = {"startConversation": [[1, "Hello"]]}
    for key in replies_to:
        plan[key] = replies_to[key]
    happened = fake_service(monkeypatch, plan, failures)
    chat, greeting = transport_directline.start(CONNECTION, BY_ENDPOINT, "")
    chat["sign_in"] = prepared
    return chat, greeting, happened


def run_steps(chat, greeting, steps):
    """Run a journey of these steps over the chat."""
    return journeys.run_journey({"step": steps}, {}, transport_directline, chat, greeting, 1)


def posted_activities(happened):
    """The activities csevals posted into the conversation, in order."""
    posted = []
    for request in happened["requests"]:
        if request[0] == "post" and request[1].endswith("/activities"):
            posted.append(request[3])
    return posted


def texts(replies):
    """What each reply says."""
    said = []
    for reply in replies:
        said.append(reply.get("text"))
    return said
