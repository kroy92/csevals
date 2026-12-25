"""Parity with the built-in evaluation: Exact match and Text match, in plain code. No judge is called."""

from check_chats import HELLO, message, trace_of

from csevals import checks, checks_text, similarity

ANSWER = "You get 20 days of paid leave a year."
CHAT = trace_of([HELLO, [message("Let me check.")], [message(ANSWER)]])


def test_the_answer_is_the_last_reply_with_text():
    assert similarity.answer_of(CHAT) == ANSWER
    two_messages = trace_of([HELLO, [message("Twenty days."), message("Anything else?")]])
    assert similarity.answer_of(two_messages) == "Twenty days.\nAnything else?"
    assert similarity.answer_of(trace_of([HELLO, []])) == ""  # the greeting is not an answer


def test_text_match_is_the_cosine_of_word_counts_and_always_the_same():
    # Word order, letter case and punctuation don't count.
    assert similarity.cosine_similarity("leave days", "Days, LEAVE!") == 1.0
    assert similarity.cosine_similarity("a b", "a c") == 0.5  # one word of two in common
    assert similarity.cosine_similarity("a b", "c d") == 0.0
    assert similarity.cosine_similarity("", "a") == 0.0
    # The same texts always give the same score: there is no judge and nothing random.
    scores = []
    while len(scores) < 3:
        scores.append(similarity.cosine_similarity(ANSWER, "You get 25 days of leave."))
    assert scores[0] == scores[1] == scores[2]
    # 9 words and 6 words, 5 of them in common, each once: 5 divided by the square root of (9 x 6).
    assert round(scores[0], 2) == 0.68


def test_text_match_passes_fails_or_is_invalid():
    expected = "Expected wording at least 90 out of 100 like the expected answer. "
    assert similarity.text_match(ANSWER, ANSWER, 90) == ("pass", expected + "Found 100.")
    assert similarity.text_match(ANSWER, ANSWER, 100)[0] == "pass"  # reaching the minimum is enough
    expected = "Expected wording at least 50 out of 100 like the expected answer. "
    assert similarity.text_match(ANSWER, "Please ask the HR team.", 50) == ("fail", expected + "Found 0.")
    assert similarity.text_match("", ANSWER, 50) == ("invalid", similarity.NO_EXPECTED_ANSWER)


def test_exact_match_needs_the_very_same_text():
    expected = "Expected exactly '" + ANSWER + "'. "
    assert similarity.exact_match(ANSWER, ANSWER) == ("pass", expected + "Found the same.")
    lower = ANSWER.lower()
    assert similarity.exact_match(ANSWER, lower) == ("fail", expected + "Found '" + lower + "'.")
    assert similarity.exact_match("", ANSWER) == ("invalid", similarity.NO_EXPECTED_ANSWER)


def grade_of(grades, check):
    """The grade of one check in a list of grades."""
    for grade in grades:
        if grade["check"] == check:
            return grade
    return None


def test_a_case_asks_for_them_with_its_columns():
    case = {"expected_answer": ANSWER, "expect_exact": "yes", "text_match_min": "80"}
    grades = checks.run_checks(case, CHAT, None)
    assert grade_of(grades, "expect_exact")["result"] == "pass"
    assert grade_of(grades, "text_match_min")["result"] == "pass"

    # Without an expected answer both are invalid, which does not fail the case.
    grades = checks.run_checks({"expect_exact": "yes", "text_match_min": "80"}, CHAT, None)
    assert grade_of(grades, "expect_exact")["result"] == "invalid"
    assert grade_of(grades, "text_match_min")["result"] == "invalid"
    assert grade_of(checks.run_checks({"expected_answer": ANSWER}, CHAT, None), "expect_exact") is None


def test_an_html_line_break_counts_as_a_new_line():
    # An agent may write a line break as <br />. The chat window shows a new line, and so do the checks.
    hours = trace_of([HELLO, [message("Open 9 to 5.<br />Closed on holidays.<BR>Call us.<br/>")]])
    assert similarity.answer_of(hours) == "Open 9 to 5.\nClosed on holidays.\nCall us."
    case = {"expected_answer": "Open 9 to 5.\nClosed on holidays.\nCall us.", "expect_exact": "yes"}
    assert grade_of(checks.run_checks(case, hours, None), "expect_exact")["result"] == "pass"
    assert checks_text.expect_regex(r"5\.\nClosed", hours)[0] == "pass"
    assert checks_text.expect_text_none("<br", hours)[0] == "pass"
