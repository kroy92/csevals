"""Run a journey: the steps in a journeys/*.toml file, one after another, for one case.

Everything sent to the agent becomes a turn, in the same shape as a recording:
    {"note": "type 'Yes'", "sent": {"type": "message", "text": "Yes"}, "replies": [activity, ...]}
A journey ends "done", "failed" (the agent did not do what a step needed) or "error" (abort_if_text
matched, so the test setup needs fixing, for example a test learner who already passed the quiz; or the
transport had a problem, like a refused sign-in).
"""

import random

from csevals import cards, journey_steps, sign_in
from csevals.exit_codes import kind_of
from csevals.project import text_in
from csevals.validate_cases import ACTIONS, VARIABLE


def run_journey(journey, case, transport, chat, greeting, seed):
    """Run every step of a journey for one case. Gives back the turns, a status and a reason."""
    turns = [{"note": "open a new chat", "sent": None, "replies": greeting}]
    # What every step needs: the transport and chat, the turns so far, and a seeded random generator.
    talk = {"transport": transport, "chat": chat, "turns": turns, "rng": random.Random(seed)}

    number = 0
    for written_step in journey["step"]:
        number = number + 1
        step = fill_in(written_step, case)
        action = action_of(step)
        where = "step " + str(number) + " (" + action + ")"
        try:
            run_step(talk, action, step)
        except ValueError as error:
            return {"turns": turns, "status": "failed", "reason": where + ": " + str(error)}
        except RuntimeError as error:
            # A transport problem (like a refused sign-in or a turn that ran out of time) is not the agent
            # failing the step, so the journey ends as an error, with the problem's kind. The turns so far
            # are kept.
            reason = where + ": " + str(error)
            return {"turns": turns, "status": "error", "reason": reason, "problem": kind_of(str(error))}

        replies = journey_steps.latest_replies(talk)
        abort_text = step.get("abort_if_text", "")
        if abort_text != "" and abort_text.lower() in journey_steps.reply_text(replies).lower():
            reason = where + ": the agent said '" + abort_text + "', so the test setup needs fixing"
            return {"turns": turns, "status": "error", "reason": reason}
        problem = unmet_expectation(step, replies)
        if problem != "":
            return {"turns": turns, "status": "failed", "reason": where + ": " + problem}
        if journey_steps.stop_said(step, replies):
            break
    return {"turns": turns, "status": "done", "reason": ""}


def fill_in(value, case):
    """Put a case's values into a step, so "{category}" becomes the case's category."""
    if isinstance(value, str):
        for name in VARIABLE.findall(value):
            value = value.replace("{" + name + "}", text_in(case, name))
        return value
    if isinstance(value, list):
        filled = []
        for item in value:
            filled.append(fill_in(item, case))
        return filled
    if isinstance(value, dict):
        filled = {}
        for key in value:
            filled[key] = fill_in(value[key], case)
        return filled
    return value


def action_of(step):
    """The one action a step does, like "send" or "press" (csevals check makes sure there is one)."""
    for key in step:
        if key in ACTIONS:
            return key
    return ""


def run_step(talk, action, step):
    """Do what one step says, like typing a message or pressing a card's button."""
    value = step[action]
    if action == "send":
        journey_steps.send_text(talk, step, value)
    elif action == "event":
        journey_steps.send_event(talk, step, value)
    elif action == "press":
        journey_steps.press(talk, step, value)
    elif action == "fill":
        journey_steps.fill(talk, step, value)
    elif action == "answer_cards":
        journey_steps.answer_cards(talk, step, value)
    elif action == "execute":
        journey_steps.execute(talk, step, value)
    elif action == "click":
        journey_steps.click(talk, step, value)
    elif action == "wait_for_text":
        journey_steps.wait_for_text(talk, step, value)
    elif action == "sign_in":
        sign_in.sign_in_step(talk, step, value)
    else:
        journey_steps.end_chat(talk, step)


def unmet_expectation(step, replies):
    """What the reply lacks that the step expected (expect_card, expect_text), or "" if nothing."""
    if step.get("expect_card") and cards.last_card(replies) is None:
        return "expected an Adaptive Card in the reply, but there was none"
    expected = step.get("expect_text", "")
    if expected != "" and expected.lower() not in journey_steps.reply_text(replies).lower():
        return "expected the reply to say '" + expected + "'"
    return ""
