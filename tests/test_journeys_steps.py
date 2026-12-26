"""Tests for journeys.py with small made-up chats: suggested actions, limits, waiting, forms and events."""

import replay_transport
from microsoft_agents.activity import Activity

from csevals import cards, journeys

# Made up: a leave form with two boxes, and an approval card with an Action.Execute button.
LEAVE_FORM = {
    "type": "AdaptiveCard",
    "body": [{"type": "Input.Text", "id": "name"}, {"type": "Input.Date", "id": "date"}],
    "actions": [{"type": "Action.Submit", "title": "Submit", "data": {"form": "leave"}}],
}
APPROVE = {"type": "Action.Execute", "title": "Approve", "verb": "approve", "data": {"request": "42"}}
APPROVAL_CARD = {"type": "AdaptiveCard", "body": [], "actions": [APPROVE]}


def message(text):
    """A made-up agent message."""
    return {"type": "message", "text": text}


def card_message(card):
    """A made-up agent message that carries one Adaptive Card."""
    return {"type": "message", "attachments": [{"contentType": cards.ADAPTIVE_CARD, "content": card}]}


def question_card(number):
    """A made-up question card with one choice box and a Submit button."""
    choices = [{"title": "Yes", "value": "y"}, {"title": "No", "value": "n"}]
    card = {
        "type": "AdaptiveCard",
        "body": [{"type": "Input.ChoiceSet", "id": "answer", "choices": choices}],
        "actions": [{"type": "Action.Submit", "title": "Submit", "data": {"qid": str(number)}}],
    }
    return card_message(card)


def run(steps, case, chat):
    """Run made-up steps on a made-up chat. chat[0] is the greeting, then one reply per thing sent."""
    turns = []
    for replies in chat:
        turns.append({"note": "made up", "replies": replies})
    chat, greeting = replay_transport.start({"about": "made up", "turns": turns})
    return journeys.run_journey({"step": steps}, case, replay_transport, chat, greeting, 1)


def sent_by(result):
    """Everything the journey sent, in order."""
    sent = []
    for turn in result["turns"]:
        if turn["sent"] is not None:
            sent.append(turn["sent"])
    return sent


def test_a_faq_follow_up_clicks_a_suggested_action():
    steps = [{"send": "{message}"}, {"click": "{suggested}"}, {"send": "{follow_up}"}]
    case = {"message": "How many leave days do I get?", "suggested": "How do I apply?"}
    case["follow_up"] = "Can I carry leave over?"
    answer = message("You get 20 days of leave a year.")
    apply_button = {"type": "imBack", "title": "How do I apply?", "value": "How do I apply?"}
    answer["suggestedActions"] = {"actions": [apply_button]}
    chat = [[message("Hello.")], [answer], [message("In the HR portal.")], [message("Up to 5 days.")]]
    result = run(steps, case, chat)

    assert result["status"] == "done"
    assert result["turns"][2]["note"] == "click 'How do I apply?'"
    assert sent_by(result) == [
        message("How many leave days do I get?"),
        message("How do I apply?"),
        message("Can I carry leave over?"),
    ]


def test_31_cards_did_not_finish_within_30():
    chat = [[message("Hello.")]]
    for number in range(1, 32):
        chat.append([question_card(number)])
    steps = [{"send": "Start the quiz"}, {"answer_cards": "first", "max_cards": 30}]
    result = run(steps, {}, chat)

    assert result["status"] == "failed"
    assert result["reason"] == "step 2 (answer_cards): did not finish within 30 cards"
    assert len(result["turns"]) == 32  # the greeting, "Start the quiz" and 30 answers

    # Exactly 30 cards, and then an end, is fine.
    result = run(steps, {}, chat[:31] + [[message("All done.")]])
    assert result["status"] == "done"


def test_wait_for_text():
    steps = [{"send": "Create a ticket"}, {"wait_for_text": "ticket created", "timeout_s": 60}]
    chat = [[message("Hello.")], [message("Working on it...")], [message("Ticket created: INC0001.")]]
    result = run(steps, {}, chat)
    assert result["status"] == "done"
    assert result["turns"][2]["sent"] is None  # waiting sends nothing

    # When nothing more comes, the step says what it waited for.
    result = run(steps, {}, chat[:2])
    assert result["reason"] == "step 2 (wait_for_text): no reply said 'ticket created' while waiting"


def test_event_fill_execute_and_end_send_the_right_activities():
    steps = [
        {"event": "startConversation"},
        {"fill": {"name": "{learner}", "date": "2026-12-31"}, "button": "Submit"},
        {"execute": "Approve"},
        {"end": True},
    ]
    chat = [[], [card_message(LEAVE_FORM)], [card_message(APPROVAL_CARD)], [message("Approved.")], []]
    result = run(steps, {"learner": "Test User"}, chat)

    assert result["status"] == "done"
    action = {"type": "Action.Execute", "verb": "approve", "data": {"request": "42"}}
    assert sent_by(result) == [
        {"type": "event", "name": "startConversation"},
        {"type": "message", "value": {"form": "leave", "name": "Test User", "date": "2026-12-31"}},
        {"type": "invoke", "name": "adaptiveCard/action", "value": {"action": action}},
        {"type": "endOfConversation"},
    ]
    for activity in sent_by(result):
        Activity.model_validate(activity)


def test_mistakes_in_a_step_are_named():
    chat = [[card_message(LEAVE_FORM)], [message("Thanks.")]]
    result = run([{"fill": {"nmae": "Test User"}}], {}, chat)
    assert result["reason"] == "step 1 (fill): the card has no input box 'nmae'"

    result = run([{"execute": "Reject"}], {}, [[card_message(APPROVAL_CARD)]])
    expected = "step 1 (execute): the card has no button 'Reject' (the card's buttons: Approve)"
    assert result["reason"] == expected

    chat = [[message("Hello.")], [message("Sorry, I didn't get that.")]]
    result = run([{"send": "Start assessment", "expect_card": True}], {}, chat)
    assert result["reason"] == "step 1 (send): expected an Adaptive Card in the reply, but there was none"
    result = run([{"send": "Start assessment", "expect_text": "Which category"}], {}, chat)
    assert result["reason"] == "step 1 (send): expected the reply to say 'Which category'"
