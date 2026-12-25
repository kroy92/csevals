"""Quick replies and hero-card buttons: find one by its title, and build what clicking it sends."""

from csevals.cards import HERO_CARDS


def quick_replies(replies):
    """The quick-reply buttons (suggested actions) of the last message in a reply that has any."""
    buttons = []
    for activity in replies:
        suggested = activity.get("suggestedActions")
        if suggested and suggested.get("actions"):
            buttons = suggested["actions"]
    return buttons


def hero_buttons(replies):
    """The buttons on hero and thumbnail cards in a reply."""
    buttons = []
    for activity in replies:
        for attachment in activity.get("attachments") or []:
            if attachment.get("contentType") in HERO_CARDS:
                for button in attachment["content"].get("buttons") or []:
                    buttons.append(button)
    return buttons


def find_click(replies, title):
    """The quick reply or hero-card button with exactly this title, or None."""
    for button in quick_replies(replies) + hero_buttons(replies):
        if button.get("title") == title:
            return button
    return None


def click_activity(button):
    """The activity to send when a quick reply or hero-card button is clicked."""
    kind = button.get("type")
    # imBack and postBack buttons send their value as the message text
    if kind == "imBack" or kind == "postBack":
        text = button.get("value")
        if text is None:
            text = button.get("title")
        return {"type": "message", "text": str(text)}
    if kind == "messageBack":
        activity = {"type": "message", "text": button.get("text") or ""}
        if button.get("value") is not None:
            activity["value"] = button["value"]
        return activity

    message = "The button '" + str(button.get("title")) + "' is " + str(kind)
    raise ValueError(message + "; clicking it sends nothing to the agent.")
