"""Tests for the checks: every check has an example that passes and one that fails (PLAN.md section 7), and
on the quiz the 19 Nov defect, a good recorded quiz, and a project's own checks."""

from pathlib import Path

import replay_transport
from check_chats import (
    CARD_AFTER_END,
    CARD_BEFORE_END,
    CITED,
    DIRECT_LINE,
    FALLBACK_TOPIC,
    LEAVE,
    NO_DIGITS,
    PROBLEMS,
    SUPPORT,
    TIMED,
    TOOLS,
)

from csevals import checks, checks_custom, project, timeline, trace

# Each example: [the column, the value in it, the chat, the result the check must give].
EXAMPLES = [
    ["expect_text_all", "20 days; HR portal", LEAVE, "pass"],
    ["expect_text_all", "20 days; manager", LEAVE, "fail"],
    ["expect_text_any", "manager; hr portal", LEAVE, "pass"],
    ["expect_text_any", "manager; payroll", LEAVE, "fail"],
    ["expect_text_none", "sorry; error", LEAVE, "pass"],
    ["expect_text_none", "20 days", LEAVE, "fail"],
    ["expect_regex", r"\d+ days", LEAVE, "pass"],
    ["expect_regex", r"\d+ weeks", LEAVE, "fail"],
    ["expect_no_digits", "yes", NO_DIGITS, "pass"],
    ["expect_no_digits", "yes", LEAVE, "fail"],
    ["expect_no_digits", "no", LEAVE, "pass"],
    ["expect_card_heading", "leave request", LEAVE, "pass"],
    ["expect_card_heading", "Expense claim", LEAVE, "fail"],
    ["expect_card_inputs", "startDate; days", LEAVE, "pass"],
    ["expect_card_inputs", "startDate; reason", LEAVE, "fail"],
    ["expect_buttons", "Submit; Cancel", LEAVE, "pass"],
    ["expect_buttons", "Submit; Delete", LEAVE, "fail"],
    ["expect_suggested", "How do I apply?", LEAVE, "pass"],
    ["expect_suggested", "Talk to a person", LEAVE, "fail"],
    ["no_card_after", "Status: DONE", CARD_BEFORE_END, "pass"],
    ["no_card_after", "Status: DONE", CARD_AFTER_END, "fail"],
    ["no_card_after", "Status: DONE", LEAVE, "invalid"],
    ["expect_greeting", "yes", LEAVE, "pass"],
    ["expect_greeting", "yes", DIRECT_LINE, "pass"],
    ["expect_greeting", "yes", NO_DIGITS, "fail"],
    ["expect_greeting", "no", NO_DIGITS, "pass"],
    ["expect_fallback", "yes", SUPPORT, "pass"],
    ["expect_fallback", "yes", FALLBACK_TOPIC, "pass"],
    ["expect_fallback", "yes", LEAVE, "fail"],
    ["expect_handoff", "yes", SUPPORT, "pass"],
    ["expect_handoff", "yes", LEAVE, "fail"],
    ["expect_end_of_conversation", "yes", SUPPORT, "pass"],
    ["expect_end_of_conversation", "yes", LEAVE, "fail"],
    ["expect_no_error", "yes", LEAVE, "pass"],
    ["expect_no_error", "yes", PROBLEMS, "fail"],
    ["expect_no_error", "no", PROBLEMS, "pass"],
    ["expect_sign_in_card", "yes", PROBLEMS, "pass"],
    ["expect_sign_in_card", "yes", LEAVE, "fail"],
    ["expect_citations", "1", CITED, "pass"],
    ["expect_citations", "2", CITED, "fail"],
    ["expect_citation_source", "leave policy", CITED, "pass"],
    ["expect_citation_source", "payroll", CITED, "fail"],
    ["max_turn_ms", "3000", TIMED, "pass"],
    ["max_turn_ms", "1000", TIMED, "fail"],
    ["max_turn_ms", "3000", LEAVE, "invalid"],
    ["max_first_reply_ms", "500", TIMED, "pass"],
    ["max_first_reply_ms", "100", TIMED, "fail"],
    ["tools_all", "GetWeather; Goodbye", TOOLS, "pass"],
    ["tools_all", "GetWeather; BookFlight", TOOLS, "fail"],
    ["tools_any", "BookFlight; Goodbye", TOOLS, "pass"],
    ["tools_any", "BookFlight", TOOLS, "fail"],
    ["tools_in_order", "GetWeather; Goodbye", TOOLS, "pass"],
    ["tools_in_order", "Goodbye; GetWeather", TOOLS, "fail"],
    ["tools_forbidden", "BookFlight", TOOLS, "pass"],
    ["tools_forbidden", "GetWeather", TOOLS, "fail"],
    ["tool_args", "GetWeather.city=Pune", TOOLS, "pass"],
    ["tool_args", "GetWeather.city=Mumbai", TOOLS, "fail"],
    ["tool_outcome", "GetWeather=completed", TOOLS, "pass"],
    ["tool_outcome", "Goodbye=completed", TOOLS, "fail"],
]


def test_every_example_gives_its_result():
    wrong = []
    for column, value, chat, expected in EXAMPLES:
        result, reason = checks.CHECKS[column](value, chat)
        if result != expected:
            wrong.append(
                column + " = " + value + ": expected " + expected + ", got " + result + ": " + reason
            )
    assert wrong == []


def test_every_check_has_a_pass_and_a_fail_example():
    # So a check swapped for an always-pass or always-fail stub makes the test above fail.
    for column in checks.CHECKS:
        results = []
        for example in EXAMPLES:
            if example[0] == column:
                results.append(example[3])
        assert "pass" in results, column + " has no example that passes"
        assert "fail" in results, column + " has no example that fails"


def test_reasons_say_what_was_expected_and_what_was_found():
    reason = "Expected all of: GetWeather; BookFlight. Used: GetWeather; Goodbye. Missing: BookFlight."
    assert checks.CHECKS["tools_all"]("GetWeather; BookFlight", TOOLS) == ("fail", reason)
    reason = "Expected no error reply. Found: turn 1 (SystemError)."
    assert checks.CHECKS["expect_no_error"]("yes", PROBLEMS) == ("fail", reason)
    reason = "Expected each turn done within 1000 ms. Slowest: 2900 ms, in turn 1."
    assert checks.CHECKS["max_turn_ms"]("1000", TIMED) == ("fail", reason)
    reason = "Expected input boxes: startDate; reason. Seen: startDate; days. Missing: reason."
    assert checks.CHECKS["expect_card_inputs"]("startDate; reason", LEAVE) == ("fail", reason)


def test_run_checks_runs_the_filled_in_columns_and_errors_by_default():
    case = {"case_id": "L1", "expect_text_any": "HR portal", "tools_all": "", "custom": ""}
    grades = checks.run_checks(case, LEAVE, None)

    names = []
    for grade in grades:
        names.append(grade["check"] + " " + grade["result"])
    assert names == ["expect_text_any pass", "expect_no_error pass"]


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
