"""Tests for the checks on the quiz: the 19 Nov defect, a good recorded quiz, and a project's own checks."""

from pathlib import Path

import replay_transport

from csevals import checks, checks_custom, project, timeline, trace

HERE = Path(__file__).resolve().parent
RECORDINGS = HERE / "fixtures" / "recordings"
QUIZ = project.load_agent(HERE.parent / "examples" / "quiz" / "agents" / "quiz")
ROWS = QUIZ["case_files"][0]["rows"]


def grade_named(grades, name):
    """The grade of one check."""
    for grade in grades:
        if grade["check"] == name:
            return grade
    return None


def test_the_19_nov_session_3_chat_fails_no_card_after():
    # After "Result: FAIL" the agent wrote a "Question 1 of 10" card into its text and answered it itself.
    recording = replay_transport.load_recording(RECORDINGS / "quiz_19nov_session3_end.json")
    chat = trace.build_trace(recording["turns"])
    grade = grade_named(checks.run_checks(ROWS[2]["values"], chat, None), "no_card_after")

    assert grade["result"] == "fail"
    found = "Found: 'Question 1 of 10' in turn 1 (written into the message text)."
    assert grade["reason"] == "Expected no card with input boxes after 'Result:** FAIL'. " + found
    card_line = 'card: "Question 1 of 10" inputs: Select your answer [Submit Answer]'
    assert card_line + " (written into the message text)" in timeline.timeline_text(chat)


def test_a_good_recorded_quiz_passes_the_quiz_checks():
    recording = replay_transport.load_recording(RECORDINGS / "quiz_session1_full.json")
    # This recording has the planner's finish event, so the tool's outcome can be checked too.
    case = dict(ROWS[0]["values"])
    case["tool_outcome"] = "StartSessionAssessment=completed"
    grades = checks.run_checks(case, trace.build_trace(recording["turns"]), None)

    results = []
    for grade in grades:
        results.append(grade["check"] + " " + grade["result"])
    assert results == ["no_card_after pass", "expect_no_error pass", "tools_all pass", "tool_outcome pass"]


def test_custom_checks_from_the_agents_checks_py(tmp_path):
    (tmp_path / "checks.py").write_text(
        "def check_score_shown(case, trace):\n"
        "    return True, 'The score was shown.'\n"
        "\n"
        "def check_with_a_mistake(case, trace):\n"
        "    return 1 / 0\n",
        encoding="utf-8",
    )
    module = checks_custom.load_custom_checks(tmp_path)
    names = "custom:check_score_shown; custom:check_with_a_mistake; custom:check_missing"
    grades = checks_custom.run_custom(names, {}, {}, module)

    shown = {"check": "custom:check_score_shown", "result": "pass", "reason": "The score was shown."}
    assert grades[0] == shown
    assert grades[1]["result"] == "invalid"
    assert grades[1]["reason"] == "The check stopped with ZeroDivisionError: division by zero"
    assert grades[2]["reason"] == "There is no function check_missing in the agent's checks.py."
    assert checks_custom.load_custom_checks(tmp_path / "no_such_agent") is None
