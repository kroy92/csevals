"""The replay transport: plays back a recorded conversation as if the agent were answering, so the tests can
run journeys without calling an agent. (csevals run --replay needs none of this: it plays a recording's turns
as they were saved, runner.py.) A recording is a JSON file like this:
    {"about": "...", "turns": [{"note": "what was sent", "replies": [activity, activity, ...]}, ...]}
The first turn holds the agent's greeting. Each later turn holds its reply to one thing we sent.
Activities are plain dictionaries, in the same shape the agent sends them.
"""

import copy
import json
from pathlib import Path


def load_recording(path):
    """Read a recording file."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def start(recording):
    """Start a chat from a recording. Gives back the chat and the agent's greeting."""
    chat = {"recording": recording, "next_turn": 1, "sent": []}
    # A copy, so the code that reads the replies can't change the recording.
    return chat, copy.deepcopy(recording["turns"][0]["replies"])


def send(chat, activity, timeout_s=None):
    """Send one activity, like {"type": "message", "text": "Yes"}, and get the next recorded reply."""
    # timeout_s is how long a live agent may take to reply. A recording replies at once, so it is not used.
    # Remember what was sent, so tests can check it.
    chat["sent"].append(activity)

    replies = play_next_turn(chat)
    if replies is None:
        count = str(len(chat["recording"]["turns"]) - 1)
        raise ValueError("The recording has no more replies. It holds " + count + " after the greeting.")
    return replies


def wait(chat, text, timeout_s=None):
    """Wait for more replies without sending anything: the next recorded turn, or nothing if there is none."""
    # A live transport waits until a reply says text or timeout_s runs out; a recording plays its next turn.
    replies = play_next_turn(chat)
    if replies is None:
        return []
    return replies


def play_next_turn(chat):
    """The replies of the next recorded turn, or None when the recording has no more."""
    turns = chat["recording"]["turns"]
    if chat["next_turn"] >= len(turns):
        return None
    replies = turns[chat["next_turn"]]["replies"]
    chat["next_turn"] = chat["next_turn"] + 1
    return copy.deepcopy(replies)
