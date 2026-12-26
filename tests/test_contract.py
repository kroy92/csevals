"""Contract tests: recorded agent activities must still fit the Agents SDK's activity model (version 1.9.0)
and must stay masked. If an SDK update changes the activity format, these tests are the first to fail."""

import json
from pathlib import Path

import pytest
from microsoft_agents.activity import Activity
from pydantic import ValidationError
from run_helpers import find_unmasked

from csevals import masking

RECORDINGS = Path(__file__).resolve().parent / "fixtures" / "recordings"


def read_recording(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_every_recorded_activity_fits_the_sdk():
    count = 0
    for path in sorted(RECORDINGS.glob("*.json")):
        for turn in read_recording(path)["turns"]:
            for activity in turn["replies"]:
                Activity.model_validate(activity)  # raises ValidationError if the shape is wrong
                count = count + 1
    assert count > 0


def test_a_broken_activity_is_rejected():
    # Shows the check above can fail: every activity needs a type.
    with pytest.raises(ValidationError):
        Activity.model_validate({"text": "an activity with no type"})


def test_recordings_are_masked():
    masking.start_fresh()
    for path in sorted(RECORDINGS.glob("*.json")):
        text = path.read_text(encoding="utf-8")
        assert find_unmasked(text) == [], path.name
        # The JSON key (with its quotes) must be gone; the word itself may appear in the "about" text.
        assert '"aadObjectId"' not in text, path.name


def test_quiz_recording_has_every_planner_event():
    recording = read_recording(RECORDINGS / "quiz_session1_full.json")
    events = []
    for turn in recording["turns"]:
        for activity in turn["replies"]:
            if activity["type"] == "event":
                events.append(activity["name"])

    assert len(recording["turns"]) == 16
    assert events == [
        "DynamicPlanReceived",
        "DynamicPlanStepTriggered",
        "DynamicPlanStepBindUpdate",
        "DynamicPlanStepFinished",
        "DynamicPlanReceived",
    ]
