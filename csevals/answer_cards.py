"""The answer_cards step: answer each question card the agent sends, until the end of the quiz or form."""

from csevals import cards, journey_steps

# The proof of concept's answer for text boxes, and its limit on the number of question cards.
TEXT_ANSWER = "Test response."
MAX_CARDS = 30


def answer_cards(talk, step, how):
    """Answer each card that asks something, until stop_when_text matches or the cards stop coming."""
    scripted = list(step.get("answers", []))
    max_cards = step.get("max_cards", MAX_CARDS)
    count = 0
    while True:
        replies = journey_steps.latest_replies(talk)
        if journey_steps.stop_said(step, replies):
            return
        boxes = []
        card = cards.last_card(replies)
        if card is not None:
            boxes = question_boxes(card, step)
        if len(boxes) == 0:
            # No more questions. If the step said how the end looks, the end must have said it.
            if "stop_when_text" in step:
                pattern = step["stop_when_text"]
                raise ValueError("the cards stopped, but no reply matched stop_when_text '" + pattern + "'")
            return
        if count == max_cards:
            raise ValueError("did not finish within " + str(max_cards) + " cards")

        answers = {}
        note = "answer"
        for box in boxes:
            shown, value = answer_for(box, how, step, talk["rng"], scripted)
            answers[box["id"]] = value
            note = note + " '" + shown + "'"
        button = journey_steps.button_on(card, step.get("button", ""))
        journey_steps.send_turn(talk, note, cards.press_activity(button, answers), step)
        count = count + 1


def question_boxes(card, step):
    """The card's input boxes that the step answers: the ones named in inputs, or all of them."""
    boxes = []
    for box in cards.inputs_of(card):
        if "inputs" not in step or box.get("id") in step["inputs"]:
            boxes.append(box)
    return boxes


def answer_for(box, how, step, rng, scripted):
    """The answer for one box: (what a person would see, the value to send)."""
    if how != "scripted":
        return cards.pick_answer(box, how, step.get("text_answer", TEXT_ANSWER), rng)

    # Scripted answers are used up in order: a choice is picked by its exact title, text is typed as written.
    if len(scripted) == 0:
        raise ValueError("the answers list ran out before the cards did")
    answer = scripted.pop(0)
    if box["type"] != "Input.ChoiceSet":
        return answer, answer
    for choice in box.get("choices") or []:
        if choice.get("title") == answer:
            return answer, choice["value"]
    raise ValueError("'" + answer + "' is not a choice on the card")
