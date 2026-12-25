"""Built-in features in a reply: citations, handoff, end of chat, errors, throttling and sign-in cards."""

CITATION_ENTITY = "https://schema.org/Message"
SIGN_IN_CARDS = ["application/vnd.microsoft.card.oauth", "application/vnd.microsoft.card.signin"]
CARD_IN_TEXT = "[Adaptive card shown to user]"


def cards_in_text(text):
    """Cards written into a message's text, each one after "[Adaptive card shown to user]"."""
    # Copilot Studio's planner sometimes does this instead of sending the card (seen in the proof of
    # concept's 19 Nov run): the heading first, then lines like "Input type- ChoiceSet, label- Retry?, ..."
    # for each input box and "Buttons: Retry, Exit".
    found = []
    pieces = text.split(CARD_IN_TEXT)
    for piece in pieces[1:]:
        card = {"heading": "", "inputs": [], "buttons": [], "in_text": True}
        for line in piece.splitlines():
            line = line.strip()
            if line.startswith("Input type-"):
                card["inputs"].append(label_of(line))
            elif line.startswith("Buttons:"):
                for title in line.replace("Buttons:", "", 1).split(","):
                    card["buttons"].append(title.strip())
            elif line != "" and card["heading"] == "":
                card["heading"] = line
        found.append(card)
    return found


def label_of(line):
    """The label in a line like "Input type- ChoiceSet, label- Retry?, choices- Yes, No"."""
    if "label- " not in line:
        return line
    after = line.split("label- ")[1]
    return after.split(", choices-")[0].strip()


def citations_of(replies, turn):
    """The citations on the agent's messages, each with the turn it came in."""
    found = []
    for activity in replies:
        for entity in activity.get("entities") or []:
            if entity.get("type") != CITATION_ENTITY:
                continue
            for citation in entity.get("citation") or []:
                appearance = citation.get("appearance") or {}
                found.append(
                    {
                        "turn": turn,
                        "position": citation.get("position"),
                        "name": appearance.get("name", ""),
                        "url": appearance.get("url", ""),
                        "abstract": appearance.get("abstract", ""),
                        "text": appearance.get("text", ""),
                    }
                )
    return found


def special_events(replies, turn):
    """Handoff, end of conversation, error, throttling and sign-in cards seen in a reply."""
    found = []
    for activity in replies:
        kind = activity.get("type")
        if kind == "event" and activity.get("name") == "handoff.initiate":
            found.append({"turn": turn, "kind": "handoff", "detail": ""})
        if kind == "endOfConversation":
            found.append({"turn": turn, "kind": "end", "detail": str(activity.get("code") or "")})
        if kind == "message":
            problem = problem_in(activity.get("text") or "", turn)
            if problem is not None:
                found.append(problem)
        for attachment in activity.get("attachments") or []:
            if attachment.get("contentType") in SIGN_IN_CARDS:
                found.append({"turn": turn, "kind": "sign_in", "detail": attachment["contentType"]})
    return found


def problem_in(text, turn):
    """An error or throttling reply as an event, or None (On Error replies say "Error code: X. ...")."""
    lower = text.lower()
    # Throttling is about capacity, not the agent, so it gets its own kind. These codes and the
    # "reached its usage limit" message are listed in Microsoft's "Resolve throttling errors in agents".
    if "reached its usage limit" in lower:
        return {"turn": turn, "kind": "throttled", "detail": "usage limit"}
    if "error code:" not in lower:
        return None
    start = lower.index("error code:") + len("error code:")
    words = text[start:].split()
    code = ""
    if len(words) > 0:
        code = words[0].strip(".")
    if code.endswith("RateLimitReached") or code == "EnforcementMessage":
        return {"turn": turn, "kind": "throttled", "detail": code}
    return {"turn": turn, "kind": "error", "detail": code}
