"""Tests for cards.py, on real cards and quick replies recorded from the quiz agent and a few small made-up
cards."""

import random
from pathlib import Path

import pytest
import replay_transport
from microsoft_agents.activity import Activity
from microsoft_agents.activity.adaptive_card_invoke_value import AdaptiveCardInvokeValue

from csevals import cards

RECORDING = Path(__file__).resolve().parent / "fixtures" / "recordings" / "quiz_session1_full.json"
TURNS = replay_transport.load_recording(RECORDING)["turns"]
SESSION_1 = "Contoso Learning Session 1: Building a Continuous Learning Culture (120 min)"

# Made up: a choice box in a column of a container, and a text box inside a show-card.
SIZE_BOX = {
    "type": "Input.ChoiceSet",
    "id": "size",
    "isMultiSelect": True,
    "choices": [{"title": "Small", "value": "s"}, {"title": "Large", "value": "l"}],
}
COLUMNS = {"type": "ColumnSet", "columns": [{"type": "Column", "items": [SIZE_BOX]}]}
MORE_CARD = {
    "type": "AdaptiveCard",
    "body": [{"type": "Input.Text", "id": "note"}],
    "actions": [{"type": "Action.Submit", "title": "Send", "data": {"form": "order"}}],
}
NESTED_CARD = {
    "type": "AdaptiveCard",
    "body": [{"type": "Container", "items": [COLUMNS]}],
    "actions": [{"type": "Action.ShowCard", "title": "More", "card": MORE_CARD}],
}

# Made up: an Action.Execute button (Universal Actions), as used in Teams.
EXECUTE_CARD = {
    "type": "AdaptiveCard",
    "body": [{"type": "Input.Text", "id": "comment"}],
    "actions": [
        {
            "type": "Action.Execute",
            "title": "Approve",
            "id": "approve",
            "verb": "approveRequest",
            "data": {"request": "42"},
        }
    ],
}


def test_last_card_in_a_reply():
    card = cards.last_card(TURNS[1]["replies"])
    assert card["body"][0]["text"] == "Which session category would you like to explore?"
    assert cards.last_card(TURNS[0]["replies"]) is None  # the greeting has no card


def test_choice_found_by_its_exact_title():
    card = cards.last_card(TURNS[2]["replies"])
    box, choice = cards.find_choice(card, SESSION_1)
    assert box["id"] == "sessionId"
    assert choice["title"] == SESSION_1


def test_a_title_that_only_starts_the_same_is_not_a_match():
    # From the proof of concept: "Session 1" must never pick "Session 10".
    session_10 = {"title": "Contoso Learning Session 10: Another session (120 min)", "value": "s10"}
    choice_box = {"type": "Input.ChoiceSet", "id": "sessionId", "choices": [session_10]}
    card = {"type": "AdaptiveCard", "body": [choice_box]}
    assert cards.find_choice(card, "Contoso Learning Session 1") == (None, None)

    # The start of a recorded title is not enough either.
    recorded_card = cards.last_card(TURNS[2]["replies"])
    assert cards.find_choice(recorded_card, "Contoso Learning Session 1") == (None, None)


def test_inputs_and_buttons_deep_inside_a_card_are_found():
    input_ids = []
    for box in cards.inputs_of(NESTED_CARD):
        input_ids.append(box["id"])
    titles = []
    for button in cards.buttons_of(NESTED_CARD):
        titles.append(button["title"])

    assert input_ids == ["size", "note"]
    assert titles == ["More", "Send"]
    assert cards.find_choice(NESTED_CARD, "Large")[0]["id"] == "size"


def test_pressing_continue_sends_the_button_data_and_the_answer():
    card = cards.last_card(TURNS[1]["replies"])
    box, choice = cards.find_choice(card, "Leadership & Culture")
    activity = cards.press_activity(cards.find_button(card, "Continue"), {box["id"]: choice["value"]})

    assert activity == {
        "type": "message",
        "value": {"actionSubmitId": "Continue", "categoryName": choice["value"]},
    }
    Activity.model_validate(activity)


def test_a_card_with_one_button_needs_no_title():
    card = cards.last_card(TURNS[1]["replies"])
    assert cards.find_button(card, "")["title"] == "Continue"
    assert cards.find_button(card, "Next") is None


def test_execute_button_sends_an_invoke_the_sdk_understands():
    activity = cards.press_activity(cards.find_button(EXECUTE_CARD, "Approve"), {"comment": "Looks fine"})

    assert activity["type"] == "invoke"
    assert activity["name"] == "adaptiveCard/action"
    value = AdaptiveCardInvokeValue.model_validate(activity["value"])
    assert value.action.verb == "approveRequest"
    assert value.action.data == {"request": "42", "comment": "Looks fine"}
    Activity.model_validate(activity)


def test_open_url_buttons_send_nothing():
    with pytest.raises(ValueError) as error:
        cards.press_activity({"type": "Action.OpenUrl", "title": "Watch", "url": "https://example.com"}, {})
    assert "only Submit and Execute buttons send anything" in str(error.value)


def test_first_and_random_answers():
    box = cards.inputs_of(cards.last_card(TURNS[4]["replies"]))[0]  # the recorded question's choice box
    title, value = cards.pick_answer(box, "first", "", random.Random(1))
    assert value == box["choices"][0]["value"]

    # The same seed always picks the same answer, so a run can be repeated exactly.
    first_try = cards.pick_answer(box, "random", "", random.Random(7))
    second_try = cards.pick_answer(box, "random", "", random.Random(7))
    assert first_try == second_try

    # Over ten seeds, "random" picks something other than the first choice at least once.
    other_picks = 0
    for seed in range(10):
        title, value = cards.pick_answer(box, "random", "", random.Random(seed))
        if value != box["choices"][0]["value"]:
            other_picks = other_picks + 1
    assert other_picks > 0


def test_a_choice_box_with_no_options_is_an_error():
    empty_box = {"type": "Input.ChoiceSet", "id": "answer", "choices": []}
    with pytest.raises(ValueError) as error:
        cards.pick_answer(empty_box, "random", "", random.Random(1))
    assert "has no options" in str(error.value)


def test_text_answer_is_cut_to_the_box_limit():
    small_box = {"type": "Input.Text", "id": "shortAnswer", "maxLength": 4}
    assert cards.pick_answer(small_box, "first", "Test response.", random.Random(1)) == ("Test", "Test")

    recorded_box = cards.inputs_of(cards.last_card(TURNS[14]["replies"]))[0]  # maxLength 200
    assert cards.pick_answer(recorded_box, "first", "Test response.", random.Random(1))[1] == "Test response."


def test_other_input_types():
    rng = random.Random(1)
    toggle = {"type": "Input.Toggle", "title": "I agree", "valueOn": "yes"}
    assert cards.pick_answer(toggle, "first", "", rng) == ("I agree", "yes")
    assert cards.pick_answer({"type": "Input.Number", "min": 3}, "first", "", rng)[1] == "3"
    date_box = {"type": "Input.Date", "value": "2026-12-31"}
    assert cards.pick_answer(date_box, "first", "", rng)[1] == "2026-12-31"
    assert cards.pick_answer({"type": "Input.Time"}, "first", "", rng)[1] == "12:00"
    with pytest.raises(ValueError):
        cards.pick_answer({"type": "Input.Rating", "id": "stars"}, "first", "", rng)


def test_multi_select_box_gets_one_offered_value():
    box = cards.find_choice(NESTED_CARD, "Small")[0]
    title, value = cards.pick_answer(box, "random", "", random.Random(3))
    assert value in ["s", "l"]


# Made up: a hero card with a messageBack button and a link button.
SHOW_MORE = {"type": "messageBack", "title": "Show more", "text": "show more", "value": {"page": 2}}
OPEN_LINK = {"type": "openUrl", "title": "Open the policy", "value": "https://example.com/policy"}
HERO_CARD = {"title": "Results", "buttons": [SHOW_MORE, OPEN_LINK]}
HERO_ATTACHMENT = {"contentType": "application/vnd.microsoft.card.hero", "content": HERO_CARD}
HERO_REPLY = [{"type": "message", "attachments": [HERO_ATTACHMENT]}]


def test_recorded_quick_replies():
    # After a session is chosen, the quiz agent asks "Are you ready...?" with Yes and No buttons.
    replies = TURNS[3]["replies"]
    titles = []
    for button in cards.quick_replies(replies):
        titles.append(button["title"])

    assert titles == ["Yes", "No"]
    assert cards.click_activity(cards.find_click(replies, "Yes")) == {"type": "message", "text": "Yes"}


def test_unknown_title_gives_none():
    assert cards.find_click(TURNS[3]["replies"], "Maybe") is None


def test_hero_card_message_back_button():
    activity = cards.click_activity(cards.find_click(HERO_REPLY, "Show more"))
    assert activity == {"type": "message", "text": "show more", "value": {"page": 2}}
    Activity.model_validate(activity)


def test_link_button_sends_nothing():
    with pytest.raises(ValueError) as error:
        cards.click_activity(cards.find_click(HERO_REPLY, "Open the policy"))
    assert "sends nothing to the agent" in str(error.value)


def test_post_back_without_a_value_sends_the_title():
    activity = cards.click_activity({"type": "postBack", "title": "Start"})
    assert activity == {"type": "message", "text": "Start"}
