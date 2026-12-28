"""The Direct Line transport: chat with an agent published to the web channel, through Direct Line 3.0 (REST).

It has start, send and wait like the Agents SDK transport:
- A token comes from the agent's token endpoint (secured access off) or is made from its Direct Line secret
  (secured access on). It is refreshed when half its life is over, because an expired token can't be.
- Replies are read by polling once a second with a watermark. Direct Line has no "last reply" signal, so a
  turn ends when a reply to what was sent has come and the agent has then been quiet for quiet_s seconds
  (3 unless agent.toml says otherwise), or on endOfConversation. A longer turn stops with an error.
- A GET is tried again after a passing problem (waiting as long as the service's Retry-After asks); a POST
  never is, because the service may already have acted on it.
"""

import secrets
import time
from urllib.parse import urlsplit

import requests

from csevals import masking, settings
from csevals.exit_codes import problem_of_status

DEFAULT_HOST = "https://directline.botframework.com"
GET_TRIES = 4
# Statuses worth another try: too many requests, and the service's own passing failures.
TRY_AGAIN = [429, 500, 502, 503, 504]
# Each chat is a new test user, dl_csevals_ and 16 random hex digits: an agent remembers a sign-in per user
# id, and every chat must start signed out. (Direct Line wants dl_ when the id is inside a token.)
USER_ID_START = "dl_csevals_"
POLL_S = 1


def start(connection, auth, locale):
    """Open a chat, in the case's locale ("" for the agent's own). Gives back the chat and the greeting."""
    # Step 1: a token, and the host to use it with.
    host, got = new_token(connection, auth)
    chat = {"host": host, "locale": locale, "watermark": "", "seen": []}
    chat["user_id"] = USER_ID_START + secrets.token_hex(8)
    chat["timeout_s"] = connection.get("turn_timeout_s", 120)
    chat["quiet_s"] = connection.get("quiet_s", 3)
    keep_token(chat, got)

    # Step 2: open the conversation. Its id is not a GUID, so masking is told to hide it.
    opened = post_json(host + "/v3/directline/conversations", chat["token"], {})
    chat["conversation_id"] = opened["conversationId"]
    masking.hide(chat["conversation_id"], "<conversation>")

    # Step 3: the startConversation event brings the greeting, so any reply is part of it. An agent without
    # a greeting says nothing, and its chat starts with an empty greeting when turn_timeout_s is over.
    started = time.monotonic()
    post_activity(chat, {"type": "event", "name": "startConversation", "channelData": {"postBack": True}})
    return chat, read_turn(chat, None, "", chat["timeout_s"], started)


def new_token(connection, auth):
    """A token from the agent's token endpoint or made from its Direct Line secret, and the host to use it
    with. It opens no conversation, so the preflight uses it to check the sign-in."""
    if auth["method"] == "directline_token_endpoint":
        endpoint = settings.get_value(connection["token_endpoint"])
        host = host_of(connection, endpoint)
        return host, get_json(endpoint, None)
    # With a secret, a token endpoint is only used to find the agent's region (region = "auto").
    endpoint = ""
    if "token_endpoint" in connection:
        endpoint = settings.get_value(connection["token_endpoint"])
    host = host_of(connection, endpoint)
    return host, post_json(host + "/v3/directline/tokens/generate", settings.get_secret(auth["secret"]), {})


def send(chat, activity, timeout_s=None):
    """Send one activity, like {"type": "message", "text": "Yes"}, and read the replies. Never sent twice."""
    started = time.monotonic()
    sent_id = post_activity(chat, activity)
    if activity.get("type") == "endOfConversation":
        # Nothing answers the end of a chat, so its turn is quiet_s seconds of listening.
        return read_turn(chat, None, "", chat["quiet_s"], started)
    if activity.get("type") == "invoke":
        # Direct Line gives the agent's own answer to an invoke (like signin/tokenExchange) back with the
        # post. What the agent says next may answer something said earlier (after a sign-in it goes on with
        # its greeting), so any reply belongs to this turn, and no reply at all is not an error.
        return read_turn(chat, None, "", time_allowed(chat, timeout_s), started)
    return read_turn(chat, sent_id, "", time_allowed(chat, timeout_s), started)


def wait(chat, text, timeout_s=None):
    """Read replies without sending anything, until one says text (any letter case) or the time is up."""
    return read_turn(chat, None, text.lower(), time_allowed(chat, timeout_s), time.monotonic())


def post_activity(chat, activity):
    """Post one activity as the test user, in the chat's locale. Gives back the id Direct Line gave it."""
    body = dict(activity)
    body["from"] = {"id": chat["user_id"]}
    if chat["locale"] != "":
        body["locale"] = chat["locale"]
    sent_id = post_json(activities_url(chat), fresh_token(chat), body)["id"]
    # Direct Line lists our activity with the agent's, and not always from the id we sent (with a token
    # endpoint's token it is from the user the token was made for), so it is known by its own id.
    chat["seen"].append(sent_id)
    return sent_id


def read_turn(chat, sent_id, text, timeout_s, started):
    """Poll once a second for the agent's replies until the turn is over. Each reply gets received_ms."""
    replies = []
    answered = False
    last_reply = started
    while True:
        time.sleep(POLL_S)
        found = new_activities(chat)
        now = time.monotonic()
        for reply in found:
            reply["received_ms"] = round((now - started) * 1000)
            replies.append(reply)
            last_reply = now
            if reply.get("type") == "endOfConversation":
                return replies
            if answers(reply, sent_id, text):
                answered = True
        if answered and now - last_reply >= chat["quiet_s"]:
            return replies
        if now - started >= timeout_s:
            if sent_id is None:
                return replies  # a greeting may be empty, and a wait_for_text step says what never came
            raise RuntimeError("timeout: the agent did not finish its reply in time")


def answers(reply, sent_id, text):
    """True when the reply answers what was sent (its replyToId), or, with nothing sent, says the text."""
    if sent_id is not None:
        return reply.get("replyToId") == sent_id
    # For the greeting the text is "", which every reply says.
    return text in str(reply.get("text", "")).lower()


def new_activities(chat):
    """The agent's activities since the last poll: none seen before and none of our own (by id)."""
    url = activities_url(chat)
    if chat["watermark"] != "":
        url = url + "?watermark=" + chat["watermark"]
    got = get_json(url, fresh_token(chat))
    # An answer without a watermark keeps the old one (Microsoft's guidance for polling).
    if got.get("watermark"):
        chat["watermark"] = got["watermark"]
    found = []
    for activity in got.get("activities", []):
        if activity.get("id") in chat["seen"]:
            continue
        chat["seen"].append(activity.get("id"))
        found.append(activity)
    return found


def activities_url(chat):
    """The address of the conversation's activities."""
    return chat["host"] + "/v3/directline/conversations/" + chat["conversation_id"] + "/activities"


def time_allowed(chat, timeout_s):
    """The step's timeout_s, or else the agent's turn_timeout_s."""
    if timeout_s is None:
        return chat["timeout_s"]
    return timeout_s


def host_of(connection, endpoint):
    """Which Direct Line host to use: the agent's region, a named region, or the global host."""
    region = connection.get("region", "")
    if region == "auto":
        # As in Microsoft's web chat sample: the agent's environment names the Direct Line host of its region.
        parts = urlsplit(endpoint)
        url = parts.scheme + "://" + parts.netloc + "/powervirtualagents/regionalchannelsettings"
        found = get_json(url + "?api-version=2022-03-01-preview", None)
        return found["channelUrlsById"]["directline"].rstrip("/")
    if region != "":
        return "https://" + region
    return DEFAULT_HOST


def get_json(url, token):
    """GET a JSON answer (with the token, if there is one). Tried again after a passing problem."""
    tries = 0
    while True:
        tries = tries + 1
        try:
            response = requests.get(url, headers=headers_for(token), timeout=30)
        except requests.RequestException as error:
            if tries == GET_TRIES:
                raise RuntimeError("connection: could not reach Direct Line: " + str(error)) from error
            time.sleep(2)
            continue
        if response.status_code == 200:
            return response.json()
        if response.status_code not in TRY_AGAIN or tries == GET_TRIES:
            raise RuntimeError(problem_text(response))
        time.sleep(seconds_to_wait(response))


def post_json(url, token, body):
    """POST a JSON body (with the token) and give back the JSON answer. Never tried again."""
    try:
        response = requests.post(url, headers=headers_for(token), json=body, timeout=30)
    except requests.RequestException as error:
        raise RuntimeError("connection: could not reach Direct Line: " + str(error)) from error
    # 201: a new conversation was started; 200: everything else that worked.
    if response.status_code != 200 and response.status_code != 201:
        raise RuntimeError(problem_text(response))
    return response.json()


def keep_token(chat, got):
    """Keep a new token in the chat, and when to refresh it: when half its life is over."""
    chat["token"] = got["token"]
    masking.hide(got["token"], "<token>")  # masking spots sign-in tokens (eyJ...) only, so it is told
    chat["refresh_at"] = time.monotonic() + got.get("expires_in", 1800) / 2


def fresh_token(chat):
    """The chat's token, refreshed first when half its life is over."""
    if time.monotonic() >= chat["refresh_at"]:
        keep_token(chat, post_json(chat["host"] + "/v3/directline/tokens/refresh", chat["token"], {}))
    return chat["token"]


def headers_for(token):
    """The request headers: the token, when there is one (a token endpoint is called without)."""
    if token is None:
        return {}
    return {"Authorization": "Bearer " + token}


def seconds_to_wait(response):
    """How long the service asks us to wait before trying again (its Retry-After), or 2 seconds."""
    asked = response.headers.get("Retry-After", "")
    if asked.isdigit():
        return int(asked)
    return 2


def problem_text(response):
    """A problem's kind and words, then the start of Direct Line's answer (like the code TokenExpired)."""
    kind, words = problem_of_status(response.status_code)
    return kind + ": " + words + ": " + response.text[:200]
