"""Tests for journeys.py on the recorded quiz: the proof of concept's values, seeds, stops and aborts."""

import copy
from pathlib import Path

import replay_transport
from microsoft_agents.activity import Activity

from csevals import journeys, project

HERE = Path(__file__).resolve().parent
RECORDING = replay_transport.load_recording(HERE / "fixtures" / "recordings" / "quiz_session1_full.json")
QUIZ = project.load_agent(HERE.parent / "examples" / "quiz" / "agents" / "quiz")
S1 = QUIZ["case_files"][0]["rows"][0]["values"]  # Leadership & Culture, Session 1: the recorded quiz


def take_quiz(journey, recording, case, seed):
    """Run a journey on a recording, as if the quiz agent were answering."""
    chat, greeting = replay_transport.start(recording)
    return journeys.run_journey(journey, case, replay_transport, chat, greeting, seed)


def sent_by(result):
    """Everything the journey sent, in order."""
    sent = []
    for turn in result["turns"]:
        if turn["sent"] is not None:
            sent.append(turn["sent"])
    return sent


def recorded_answers():
    """The answers the proof of concept picked, read from the recording's notes."""
    answers = []
    for turn in RECORDING["turns"]:
        note = turn["note"]
        if note.startswith("answer '"):
            # The note is: answer 'the answer', so keep what is between the quotes.
            answers.append(note[8:-1])
    return answers


def poc_values():
    """What the proof of concept sent in this quiz, built the way its agent_chat.py builds it."""
    sent = [
        {"type": "message", "text": "Start assessment"},
        {"type": "message", "value": {"actionSubmitId": "Continue", "categoryName": "<id-15>"}},
        {"type": "message", "value": {"actionSubmitId": "Continue", "sessionId": "<id-19>"}},
        {"type": "message", "text": "Yes"},
    ]
    answers = recorded_answers()
    for number in range(len(answers)):
        # agent_chat.py: the card is the first attachment of the last message that has one ...
        for activity in RECORDING["turns"][4 + number]["replies"]:
            if activity["type"] == "message" and activity.get("attachments"):
                card = activity["attachments"][0]["content"]
        # ... and it sends the first button's data plus the value of the "answer" or "shortAnswer" box.
        value = dict(card["actions"][0]["data"])
        for item in card["body"]:
            if item.get("id") == "shortAnswer":
                value["shortAnswer"] = answers[number]
            if item.get("id") == "answer":
                for choice in item["choices"]:
                    if choice["title"] == answers[number]:
                        value["answer"] = choice["value"]
        sent.append({"type": "message", "value": value})
    return sent


def test_the_quiz_replay_sends_the_proof_of_concepts_exact_values():
    journey = copy.deepcopy(QUIZ["journeys"]["take_quiz"])
    journey["step"][4]["answer_cards"] = "scripted"
    journey["step"][4]["answers"] = recorded_answers()
    result = take_quiz(journey, RECORDING, S1, 1)

    assert result["status"] == "done"
    assert len(recorded_answers()) == 11
    assert sent_by(result) == poc_values()
    for activity in sent_by(result):
        Activity.model_validate(activity)


def test_the_same_seed_gives_the_same_random_answers():
    journey = QUIZ["journeys"]["take_quiz"]
    first_run = take_quiz(journey, RECORDING, S1, 7)
    second_run = take_quiz(journey, RECORDING, S1, 7)

    assert first_run["status"] == "done"
    assert len(first_run["turns"]) == 16  # the greeting, 4 steps and 11 answers; it stops at the result
    assert sent_by(first_run) == sent_by(second_run)


def test_a_learner_who_already_passed_is_a_setup_error():
    recording = copy.deepcopy(RECORDING)
    reply = {"type": "message", "text": "You have already passed the assessment for this session."}
    recording["turns"][3]["replies"] = [reply]
    result = take_quiz(QUIZ["journeys"]["take_quiz"], recording, S1, 1)

    assert result["status"] == "error"
    assert result["reason"].startswith("step 3 (press): the agent said 'already passed the assessment'")
    assert len(result["turns"]) == 4  # the greeting and 3 steps; the quiz is never started


def test_pass_mark_alone_is_not_a_quiz_result():
    # "Pass mark: 80%" contains "pass", which fooled the proof of concept's final check.
    recording = copy.deepcopy(RECORDING)
    recording["turns"][15]["replies"] = [{"type": "message", "text": "Thank you! Pass mark: 80%."}]
    result = take_quiz(QUIZ["journeys"]["take_quiz"], recording, S1, 1)

    assert result["status"] == "failed"
    assert "the cards stopped, but no reply matched stop_when_text" in result["reason"]


def test_a_category_that_is_not_on_the_card_stops_the_journey():
    case = dict(S1)
    case["category"] = "Leadership"  # only the start of "Leadership & Culture"
    result = take_quiz(QUIZ["journeys"]["take_quiz"], RECORDING, case, 1)

    assert result["status"] == "failed"
    assert result["reason"] == "step 2 (press): 'Leadership' is not a choice on the card"
