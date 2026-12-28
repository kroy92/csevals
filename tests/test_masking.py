"""Tests for masking: nothing secret may be printed or saved."""

from run_helpers import find_unmasked, made_up_token

from csevals import masking

GUID_1 = "1f6c2a4e-8b3d-4c1a-9e2f-0a1b2c3d4e5f"
GUID_2 = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
# A made-up token with the same shape as a real one: header.payload.signature
FAKE_TOKEN = made_up_token('{"alg":"RS256"}', '{"sub":"test"}')


def setup_function():
    # pytest runs this before each test, so every test starts with nothing remembered.
    masking.start_fresh()


def test_each_guid_gets_its_own_short_name():
    text = masking.mask_text("user " + GUID_1 + " in chat " + GUID_2 + " and again " + GUID_1)
    assert text == "user <id-1> in chat <id-2> and again <id-1>"


def test_capital_letters_make_no_difference_to_a_guid():
    assert masking.mask_text(GUID_1.upper()) == masking.mask_text(GUID_1)


def test_token_and_email_are_hidden():
    text = masking.mask_text("Bearer " + FAKE_TOKEN + " for test.user@contoso.com")
    assert text == "Bearer <token> for <email>"


def test_a_key_after_an_ids_at_sign_is_hidden():
    # The shape seen in a handoff transcript's chat members: an id, "@", then 84 letters and digits.
    member = GUID_1 + "@" + "Ab3" * 28
    assert masking.mask_text(member) == "<id-1>@<key>"
    assert find_unmasked(member) == ["GUID", "key"]
    assert masking.mask_text("test.user@contoso.com") == "<email>"  # an e-mail address stays one


def test_hidden_values_are_replaced():
    masking.hide("s3cret-value", "<secret>")
    masking.hide("Test Learner", "<test-user>")
    text = masking.mask_text("Congratulations, Test Learner! key=s3cret-value")
    assert text == "Congratulations, <test-user>! key=<secret>"


def test_empty_value_is_not_remembered():
    masking.hide("", "<secret>")
    assert masking.HIDDEN_VALUES == []


def test_mask_data_masks_inside_lists_and_dictionaries():
    activity = {
        "type": "message",
        "conversation": {"id": GUID_1},
        "recipient": {"id": GUID_2, "aadObjectId": GUID_2, "role": "user"},
        "text": "Mail test.user@contoso.com",
        "attachments": [{"content": {"body": [{"text": "Token " + FAKE_TOKEN}]}}],
        "count": 3,
        "ok": True,
    }
    masked = masking.mask_data(activity)

    assert masked["conversation"]["id"] == "<id-1>"
    assert masked["recipient"] == {"id": "<id-2>", "role": "user"}  # aadObjectId is dropped
    assert masked["text"] == "Mail <email>"
    assert masked["attachments"][0]["content"]["body"][0]["text"] == "Token <token>"
    assert masked["count"] == 3
    assert masked["ok"] is True
    # The original is left as it was.
    assert activity["conversation"]["id"] == GUID_1


def test_find_unmasked_names_what_is_still_showing():
    masking.hide("s3cret-value", "<secret>")
    raw = GUID_1 + " " + FAKE_TOKEN + " test.user@contoso.com s3cret-value"

    assert find_unmasked(raw) == ["GUID", "token", "e-mail", "<secret>"]
    assert find_unmasked(masking.mask_text(raw)) == []


def test_say_prints_masked_text(capsys):
    masking.say("conversation " + GUID_1)
    assert capsys.readouterr().out.strip() == "conversation <id-1>"
