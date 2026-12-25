"""Run the plain-code checks a case asks for: one check for each check column the case fills in.

Every check gets the text in its column and the chat's trace. It gives back a result ("pass", "fail", or
"invalid" when it could not check anything) and a reason that says what was expected and what was found.
"""

from csevals import checks_builtin, checks_cards, checks_custom, checks_text, checks_tools, similarity
from csevals.validate_cases import text_in

# Each check column, and the function that checks it.
CHECKS = {
    "expect_text_all": checks_text.expect_text_all,
    "expect_text_any": checks_text.expect_text_any,
    "expect_text_none": checks_text.expect_text_none,
    "expect_regex": checks_text.expect_regex,
    "expect_no_digits": checks_text.expect_no_digits,
    "expect_card_heading": checks_cards.expect_card_heading,
    "expect_card_inputs": checks_cards.expect_card_inputs,
    "expect_buttons": checks_cards.expect_buttons,
    "expect_suggested": checks_cards.expect_suggested,
    "no_card_after": checks_cards.no_card_after,
    "expect_greeting": checks_builtin.expect_greeting,
    "expect_fallback": checks_builtin.expect_fallback,
    "expect_handoff": checks_builtin.expect_handoff,
    "expect_end_of_conversation": checks_builtin.expect_end_of_conversation,
    "expect_no_error": checks_builtin.expect_no_error,
    "expect_sign_in_card": checks_builtin.expect_sign_in_card,
    "expect_citations": checks_builtin.expect_citations,
    "expect_citation_source": checks_builtin.expect_citation_source,
    "max_turn_ms": checks_builtin.max_turn_ms,
    "max_first_reply_ms": checks_builtin.max_first_reply_ms,
    "tools_all": checks_tools.tools_all,
    "tools_any": checks_tools.tools_any,
    "tools_in_order": checks_tools.tools_in_order,
    "tools_forbidden": checks_tools.tools_forbidden,
    "tool_args": checks_tools.tool_args,
    "tool_outcome": checks_tools.tool_outcome,
}


def run_checks(case, trace, custom_checks):
    """Run every check the case fills in, then its custom checks. Gives back a list of grades."""
    # custom_checks is the agent's checks.py, from checks_custom.load_custom_checks (None if it has none).
    grades = []
    for column in CHECKS:
        value = text_in(case, column)
        if column == "expect_no_error" and value == "":
            value = "yes"  # checked unless the case says no
        if value != "":
            result, reason = CHECKS[column](value, trace)
            grades.append({"check": column, "result": result, "reason": reason})
    # Exact match and Text match need two columns (expected_answer and their own), so they get the whole case.
    for grade in similarity.answer_checks(case, trace):
        grades.append(grade)
    for grade in checks_custom.run_custom(text_in(case, "custom"), case, trace, custom_checks):
        grades.append(grade)
    return grades
