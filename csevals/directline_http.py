"""HTTP for the Direct Line transport. A GET is tried again after a passing problem (waiting as long as the
service's Retry-After asks); a POST never is, because the service may already have acted on it. A chat's
token is refreshed when half its life is over, because an expired token can't be refreshed.
"""

import time

import requests

from csevals import masking
from csevals.transport_problems import problem_of_status

GET_TRIES = 4
# Statuses worth another try: too many requests, and the service's own passing failures.
TRY_AGAIN = [429, 500, 502, 503, 504]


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
