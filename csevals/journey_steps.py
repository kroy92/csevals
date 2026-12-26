"""The journey steps. Each one sends one thing to the agent (or waits) and keeps what happened as a turn.

Messages keep to project.toml [limits] max_messages_per_minute. Agents in trial and developer environments
allow about 10 generative requests a minute and answer more with throttling errors, so each worker waits long
enough between two of its own messages; events and invokes are not counted.
"""

import re
import time

from csevals import buttons, cards

# This worker's pacing: the least time between two of its messages, and when it sent the last one.
PACE = {"gap_s": 0, "last_sent": None}


def start_pacing(limits, workers):
    """Set this worker's gap between messages: its share of max_messages_per_minute (no limit, no gap)."""
    PACE["gap_s"] = 0
    PACE["last_sent"] = None
    per_minute = limits.get("max_messages_per_minute")
    if per_minute:
        PACE["gap_s"] = 60 * workers / per_minute


def pace():
    """Before a message: wait until the gap since this worker's last message is over, then note the time."""
    if PACE["last_sent"] is not None:
        wait_s = PACE["gap_s"] - (time.monotonic() - PACE["last_sent"])
        if wait_s > 0:
            time.sleep(wait_s)
    PACE["last_sent"] = time.monotonic()


def send_turn(talk, note, activity, step):
    """Send one activity, keep it and the agent's replies as a turn, and give back the replies."""
    if activity.get("type") == "message":
        pace()
    replies = talk["transport"].send(talk["chat"], activity, step.get("timeout_s"))
    talk["turns"].append({"note": note, "sent": activity, "replies": replies})
    return replies


def latest_replies(talk):
    """The agent's replies in the latest turn (at the start, its greeting)."""
    return talk["turns"][-1]["replies"]


def reply_text(replies):
    """Join the text of all agent messages, as the proof of concept's get_text did."""
    text = ""
    for activity in replies:
        if activity.get("type") == "message" and activity.get("text"):
            text = text + activity["text"] + "\n"
    return text


def stop_said(step, replies):
    """True if the step has a stop_when_text pattern and a reply matches it."""
    if "stop_when_text" not in step:
        return False
    return re.search(step["stop_when_text"], reply_text(replies)) is not None


def latest_card(talk):
    """The last Adaptive Card in the latest reply. A plain error if there is none."""
    card = cards.last_card(latest_replies(talk))
    if card is None:
        raise ValueError("the reply has no Adaptive Card")
    return card


def button_on(card, title):
    """The card's button with this title. A plain error that lists the card's buttons if it is not there."""
    button = cards.find_button(card, title)
    if button is None:
        titles = []
        for each in cards.buttons_of(card):
            titles.append(str(each.get("title")))
        message = "the card has no button '" + title + "'"
        if title == "":
            message = 'the step needs button = "..." to say which button to press'
        raise ValueError(message + " (the card's buttons: " + ", ".join(titles) + ")")
    return button


def send_text(talk, step, text):
    """Type a message."""
    send_turn(talk, "type '" + text + "'", {"type": "message", "text": text}, step)


def send_event(talk, step, name):
    """Send an event, like startConversation, with the step's value if it has one."""
    activity = {"type": "event", "name": name}
    if "value" in step:
        activity["value"] = step["value"]
    send_turn(talk, "send the event '" + name + "'", activity, step)


def end_chat(talk, step):
    """Tell the agent the conversation is over."""
    send_turn(talk, "end the chat", {"type": "endOfConversation"}, step)


def press(talk, step, title):
    """Pick the choice with exactly this title on the latest card, and press the card's button."""
    card = latest_card(talk)
    box, choice = cards.find_choice(card, title)
    if box is None:
        raise ValueError("'" + title + "' is not a choice on the card")
    button = button_on(card, step.get("button", ""))
    activity = cards.press_activity(button, {box["id"]: choice["value"]})
    send_turn(talk, "pick '" + title + "'", activity, step)


def fill(talk, step, answers):
    """Fill in the latest card's input boxes by their ids, and press the card's button."""
    card = latest_card(talk)
    ids = []
    for box in cards.inputs_of(card):
        ids.append(box.get("id"))
    for input_id in answers:
        if input_id not in ids:
            raise ValueError("the card has no input box '" + input_id + "'")
    button = button_on(card, step.get("button", ""))
    send_turn(talk, "fill in the card", cards.press_activity(button, answers), step)


def execute(talk, step, title):
    """Press a button on the latest card without filling anything in (for Action.Execute buttons)."""
    button = button_on(latest_card(talk), title)
    send_turn(talk, "press '" + title + "'", cards.press_activity(button, {}), step)


def click(talk, step, title):
    """Click a quick reply or a hero-card button in the latest reply."""
    button = buttons.find_click(latest_replies(talk), title)
    if button is None:
        raise ValueError("the reply has no quick reply or button '" + title + "'")
    send_turn(talk, "click '" + title + "'", buttons.click_activity(button), step)


def wait_for_text(talk, step, text):
    """Wait, without sending anything, for a reply that says this text."""
    replies = talk["transport"].wait(talk["chat"], text, step.get("timeout_s"))
    talk["turns"].append({"note": "wait for '" + text + "'", "sent": None, "replies": replies})
    if text.lower() not in reply_text(replies).lower():
        raise ValueError("no reply said '" + text + "' while waiting")
