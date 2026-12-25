"""Tests for buttons.py: the quiz agent's recorded Yes/No quick replies and a small made-up hero card."""

from pathlib import Path

import pytest
from microsoft_agents.activity import Activity

from csevals import buttons, transport_replay

RECORDING = Path(__file__).resolve().parent / "fixtures" / "recordings" / "quiz_session1_full.json"
TURNS = transport_replay.load_recording(RECORDING)["turns"]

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
    for button in buttons.quick_replies(replies):
        titles.append(button["title"])

    assert titles == ["Yes", "No"]
    assert buttons.click_activity(buttons.find_click(replies, "Yes")) == {"type": "message", "text": "Yes"}


def test_unknown_title_gives_none():
    assert buttons.find_click(TURNS[3]["replies"], "Maybe") is None


def test_hero_card_message_back_button():
    activity = buttons.click_activity(buttons.find_click(HERO_REPLY, "Show more"))
    assert activity == {"type": "message", "text": "show more", "value": {"page": 2}}
    Activity.model_validate(activity)


def test_link_button_sends_nothing():
    with pytest.raises(ValueError) as error:
        buttons.click_activity(buttons.find_click(HERO_REPLY, "Open the policy"))
    assert "sends nothing to the agent" in str(error.value)


def test_post_back_without_a_value_sends_the_title():
    activity = buttons.click_activity({"type": "postBack", "title": "Start"})
    assert activity == {"type": "message", "text": "Start"}
