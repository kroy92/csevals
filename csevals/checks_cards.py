"""Card checks: card headings, input boxes and buttons, quick replies, and no input card after the end."""

import re

from csevals.validate_cases import listed, split_list


def all_cards(trace):
    """Every card the agent sent (or wrote into a message), in order."""
    found = []
    for turn in trace["turns"]:
        for message in turn["messages"]:
            for card in message["cards"]:
                found.append(card)
    return found


def expect_card_heading(value, trace):
    """A card's heading contains this text (any letter case)."""
    headings = []
    for card in all_cards(trace):
        if value.lower() in card["heading"].lower():
            return "pass", "Expected a card headed '" + value + "'. Found: '" + card["heading"] + "'."
        headings.append(card["heading"])
    return "fail", "Expected a card headed '" + value + "'. Card headings: " + listed(headings) + "."


def expect_card_inputs(value, trace):
    """Every input box id in the list is on a card."""
    seen = []
    for card in all_cards(trace):
        for name in card["inputs"]:
            if name not in seen:
                seen.append(name)
    return all_seen("input boxes", value, seen)


def expect_buttons(value, trace):
    """Every button title in the list is on a card."""
    seen = []
    for card in all_cards(trace):
        for title in card["buttons"]:
            if title not in seen:
                seen.append(title)
    return all_seen("buttons", value, seen)


def expect_suggested(value, trace):
    """Every quick reply title in the list was offered."""
    seen = []
    for turn in trace["turns"]:
        for title in turn["suggested_actions"]:
            if title not in seen:
                seen.append(title)
    return all_seen("quick replies", value, seen)


def all_seen(what, value, seen):
    """Pass when every item in the list (exact text) was seen."""
    missing = []
    for item in split_list(value):
        if item not in seen:
            missing.append(item)
    reason = "Expected " + what + ": " + value + ". Seen: " + listed(seen) + "."
    if len(missing) > 0:
        return "fail", reason + " Missing: " + "; ".join(missing) + "."
    return "pass", reason


def no_card_after(value, trace):
    """After a reply that matches the pattern, no card with input boxes arrives."""
    matched = ""
    for turn in trace["turns"]:
        for message in turn["messages"]:
            if matched == "":
                found = re.search(value, message["text"])
                if found is not None:
                    matched = found.group(0)
            card = card_with_inputs(message)
            if matched != "" and card is not None:
                expected = "Expected no card with input boxes after '" + matched + "'. "
                found_text = "Found: '" + card["heading"] + "' in turn " + str(turn["index"])
                return "fail", expected + found_text + how_it_came(card) + "."
    if matched == "":
        return "invalid", "No reply matched " + value + ", so there was nothing to check."
    return "pass", "Expected no card with input boxes after '" + matched + "'. Found: none."


def card_with_inputs(message):
    """The first card of a message that has input boxes, or None."""
    for card in message["cards"]:
        if len(card["inputs"]) > 0:
            return card
    return None


def how_it_came(card):
    """Words to add when the agent only wrote the card into its text instead of sending it."""
    if card["in_text"]:
        return " (written into the message text)"
    return ""
