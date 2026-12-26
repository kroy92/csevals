"""A live chat for one case: open a chat with the agent through its transport, signed in as agent.toml says,
run the case's journey (or send its one message), and give back the turns in a recording's shape.

It runs after the preflight checked every sign-in. A run never asks anyone to sign in in the middle of it, so
a user's sign-in comes only from the one saved on this computer (auth_user.py).
"""

import random
import time

from csevals import auth_user, credentials, journeys, sign_in, transport_directline, transport_sdk
from csevals.exit_codes import kind_of
from csevals.project import text_in


def play_live(agent, case, project_folder):
    """Chat with the agent for one case. Gives back the turns, how the journey ended, and when it ran."""
    journey_name, journey = journey_of(agent, case)
    chat_result = {"judged": None, "journey_name": journey_name, "started": time.time()}
    chat_result["transport"] = agent["settings"]["connection"]["transport"]
    try:
        transport, chat, greeting = open_chat(agent, case, project_folder)
    except RuntimeError as error:
        # The chat never opened (like a refused sign-in): an error with the problem's kind, and no turns.
        chat_result["turns"] = [{"note": "open a new chat", "replies": []}]
        reason = "open a new chat: " + str(error)
        chat_result["journey"] = {"status": "error", "reason": reason, "problem": kind_of(str(error))}
        chat_result["finished"] = time.time()
        return chat_result

    # The random answers come from this seed, which is kept with the journey's result.
    seed = random.randrange(1000000)
    played = journeys.run_journey(journey, case, transport, chat, greeting, seed)
    chat_result["turns"] = played["turns"]
    chat_result["journey"] = {"status": played["status"], "reason": played["reason"], "seed": seed}
    if "problem" in played:
        chat_result["journey"]["problem"] = played["problem"]
    chat_result["finished"] = time.time()
    return chat_result


def journey_of(agent, case):
    """The case's journey and its name: its own, else one message when it has one, else the default one."""
    name = text_in(case, "journey")
    if name == "" and text_in(case, "message") != "":
        return "", {"step": [{"send": text_in(case, "message")}]}
    if name == "":
        name = agent["settings"]["defaults"]["journey"]
    return name, agent["journeys"][name]


def open_chat(agent, case, project_folder):
    """Open a chat in the case's locale. Gives back the transport, the chat and the agent's greeting."""
    connection = agent["settings"]["connection"]
    auth = agent["settings"]["auth"]
    # The case's locale, else the agent's [connection] locale, else "" (the agent's own language).
    locale = text_in(case, "locale")
    if locale == "":
        locale = connection.get("locale", "")
    if connection["transport"] == "directline":
        transport = transport_directline
        chat, greeting = transport_directline.start(connection, auth, locale)
    else:
        transport = transport_sdk
        scope = transport_sdk.token_scope(connection)
        if auth["method"].startswith("user_"):
            token = auth_user.get_token(agent, project_folder, scope, False)
        else:
            token = credentials.app_token(agent, scope)
        chat, greeting = transport_sdk.start(connection, token, locale)
    # What the journey's sign_in steps answer the agent's sign-in cards with (sign_in.py).
    chat["sign_in"] = sign_in.chat_sign_in(agent, project_folder)
    return transport, chat, greeting
