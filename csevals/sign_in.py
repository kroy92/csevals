"""A journey's sign_in step: answer the sign-in card of an agent set to "Authenticate manually". The agent
sends its card over Direct Line and over the Agents SDK alike.

The agent.toml [auth] sign_in says how (PLAN.md sections 2.3 and 4.3):
- sso: the card's tokenExchangeResource asks for a token to the agent's Token exchange URL. csevals takes
  the test user's token from the saved sign-in (csevals signin) and sends it in the invoke
  signin/tokenExchange, as Microsoft's SSO sample does. Then the agent goes on without showing the card.
- token_post: for a generic OAuth provider. The token in [auth] sso_token is posted to the card's secure
  address (tokenPostResource.sasUrl), and the agent goes on. Direct Line only: the agent's answer is read
  without sending anything.
- manual: a person opens the card's sign-in link, signs in and types the validation code. Only with a person
  at the keyboard, never unattended. Best effort: a sign-in page may not give a code to a custom app.
"""

import sys

import requests

from csevals import auth_user, journey_steps, masking, settings
from csevals.trace_features import SIGN_IN_CARDS


def chat_sign_in(agent, project_folder):
    """What a chat's sign_in steps need: the agent's [auth] sign_in, and for sso and token_post a token."""
    auth = agent["settings"]["auth"]
    mode = auth.get("sign_in", "")
    prepared = {"mode": mode, "token": "", "scope": ""}
    if mode == "sso":
        prepared["scope"] = settings.get_value(auth["sso_scope"])
        # Only the saved sign-in: a run never asks anyone to sign in (csevals signin does that once).
        prepared["token"] = auth_user.get_token(agent, project_folder, prepared["scope"], False)
        masking.hide(prepared["token"], "<token>")
    if mode == "token_post":
        prepared["token"] = settings.get_secret(auth["sso_token"])
    return prepared


def sign_in_step(talk, step, mode):
    """Answer the sign-in card in the latest reply, the way mode (sso, token_post or manual) says."""
    card = sign_in_card(journey_steps.latest_replies(talk))
    if card is None:
        # Over the Agents SDK the agent remembers the user's sign-in, so its card comes only the first time.
        if step.get("only_if_asked"):
            return
        raise ValueError("expected a sign-in card in the reply, but there was none")
    if mode == "sso":
        exchange_token(talk, step, card)
    elif mode == "token_post":
        post_token(talk, step, card)
    else:
        sign_in_by_hand(talk, step, card)


def sign_in_card(replies):
    """The content of the last sign-in card in the replies, or None."""
    found = None
    for activity in replies:
        for attachment in activity.get("attachments", []):
            if attachment.get("contentType") in SIGN_IN_CARDS:
                found = attachment.get("content", {})
    return found


def exchange_token(talk, step, card):
    """SSO: send the test user's token to the agent in the invoke signin/tokenExchange."""
    resource = card.get("tokenExchangeResource")
    if resource is None:
        raise ValueError("the sign-in card has no tokenExchangeResource, so SSO can't answer it")
    prepared = talk["chat"]["sign_in"]
    # The token goes only to the agent's own Token exchange URL, never to another address a card names.
    if resource.get("uri") != prepared["scope"]:
        message = "sign-in: the card asks for a token to another address than [auth] sso_scope"
        raise RuntimeError(message + ", so csevals sends none")
    value = {"id": resource.get("id"), "connectionName": card.get("connectionName")}
    value["token"] = prepared["token"]
    activity = {"type": "invoke", "name": "signin/tokenExchange", "value": value}
    failed = "sign-in: the SSO token exchange did not work: "
    try:
        replies = journey_steps.send_turn(talk, "sign in with SSO", activity, step)
    except RuntimeError as error:
        # Over Direct Line a failed exchange comes back as an error answer to the invoke (a web chat would
        # then show the card).
        raise RuntimeError(failed + str(error)) from error
    refusal = exchange_refusal(replies)
    if refusal != "":
        raise RuntimeError(failed + refusal)


def exchange_refusal(replies):
    """Over the Agents SDK, why the agent refused the token exchange, or "" if it did not."""
    # The agent says so in an invokeResponse activity with an error status, like 412.
    for reply in replies:
        answer = reply.get("value", {})
        if reply.get("type") == "invokeResponse" and answer.get("status", 200) >= 400:
            words = "the agent answered " + str(answer["status"])
            detail = answer.get("body", {}).get("failureDetail", "")
            if detail != "":
                words = words + ": " + detail
            return words
    return ""


def post_token(talk, step, card):
    """A generic OAuth provider: post the token to the card's secure address, then read the replies."""
    address = card.get("tokenPostResource", {}).get("sasUrl")
    if address is None:
        raise ValueError("the sign-in card has no tokenPostResource, so no token can be posted")
    try:
        response = requests.post(address, json={"token": talk["chat"]["sign_in"]["token"]}, timeout=30)
    except requests.RequestException as error:
        # Not the error's own words: they could show the secure address, which is a secret.
        raise RuntimeError("connection: could not reach the sign-in card's secure address") from error
    if response.status_code >= 300:
        raise RuntimeError("sign-in: the posted token was refused (" + str(response.status_code) + ")")
    # Nothing was sent in the chat, so the agent's answer is read the way a wait_for_text step reads.
    replies = talk["transport"].wait(talk["chat"], "", step.get("timeout_s"))
    talk["turns"].append({"note": "post the sign-in token", "sent": None, "replies": replies})


def sign_in_by_hand(talk, step, card):
    """A person signs in with the card's link and types the validation code, which is sent as a message."""
    # Pipelines, parallel workers and pytest's captured input have no keyboard, and then isatty() is False.
    if not sys.stdin.isatty():
        message = "sign-in: manual sign-in needs a person at the keyboard"
        raise RuntimeError(message + ", so it can't run unattended")
    link = sign_in_link(card)
    # print, not masking.say: the person needs the link exactly as it is. It is shown here and never saved.
    print("Sign in as the agent's test user: " + link, flush=True)
    code = input("Then type the validation code the page shows: ").strip()
    masking.hide(code, "<validation code>")
    journey_steps.send_turn(talk, "type the validation code", {"type": "message", "text": code}, step)


def sign_in_link(card):
    """The address behind the card's sign-in button."""
    for button in card.get("buttons", []):
        if button.get("type") == "signin" or button.get("type") == "openUrl":
            return button.get("value", "")
    raise ValueError("the sign-in card has no sign-in button")
