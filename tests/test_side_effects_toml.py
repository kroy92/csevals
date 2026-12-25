"""side_effects.toml: the rules a check can give, and the mistakes csevals check finds in the file."""

import copy

from dataverse_fakes import QUIZ, SHUFFLED, TABLE, answer_key

from csevals import validate_side_effects
from csevals.side_effect_rules import grade_rows


def test_the_answer_key_rule_of_the_proof_of_concept():
    check = TABLE["check"][1]
    expected = "Expected contoso_correctanswer spread evenly over A, B, C, D, at most 2 the same in a row. "

    assert grade_rows(check, answer_key(SHUFFLED)) == ("pass", "Found 11 rows, as expected.")
    found = "Found A A A B B C C D D B: 3 the same in a row."
    assert grade_rows(check, answer_key(["A", "A", "A", "B", "B", "C", "C", "D", "D", "B"])) == (
        "fail",
        expected + found,
    )
    found = "Found A B A B A C A D A B: A 5 (expected 2 to 3), C 1 (expected 2 to 3), D 1 (expected 2 to 3)."
    assert grade_rows(check, answer_key(["A", "B", "A", "B", "A", "C", "A", "D", "A", "B"])) == (
        "fail",
        expected + found,
    )
    assert grade_rows(check, answer_key(["NA"])) == ("fail", expected + "Found none of them.")


def side_effect_problems(table):
    """The problems csevals check finds in a changed copy of the quiz's side_effects.toml."""
    agent = dict(QUIZ)
    agent["side_effects"] = table
    problems = []
    validate_side_effects.check_side_effects(agent, problems)
    return problems


def test_the_quiz_side_effects_are_ok():
    assert side_effect_problems(TABLE) == []


def test_a_query_must_keep_to_one_case():
    where = "agents/quiz/side_effects.toml check 1"
    keep = ": the query must keep to one case's rows: use {learner_filter}, {case_started} and"
    keep = keep + " {case_finished}, or a value of a row an earlier check saved"

    # The proof of concept read any learner's newest attempts.
    table = copy.deepcopy(TABLE)
    newest = "contoso_assessmenttakens?$select=contoso_score&$orderby=createdon desc&$top=3"
    table["check"][0]["query"] = newest
    assert side_effect_problems(table) == [where + keep]

    query = "contoso_assessmenttakens?$filter={learner_filter}"
    table["check"][0]["query"] = query + " and createdon ge {case_start}"
    assert side_effect_problems(table) == [
        where + " query: unknown value 'case_start' (did you mean 'case_started'?)",
        where + keep,
    ]


def test_side_effects_toml_mistakes_are_named():
    where = "agents/quiz/side_effects.toml"
    table = copy.deepcopy(TABLE)
    table["url"] = "https://org.crm.dynamics.com"
    table["journeys"] = ["take_quizz"]
    table["learner"]["filter"] = "_createdby_value eq '{test_user}'"
    del table["check"][0]["rows"]
    del table["check"][0]["not_null"]
    table["check"][1]["balanced"]["values"] = []
    table["check"][1]["balanced"]["max_run"] = 0

    assert side_effect_problems(table) == [
        where + ": 'url' must be written as env:NAME (IDs and secrets stay out of files)",
        where + " [learner] filter: must use {learner_id}, the id the lookup found",
        where + " journeys: unknown journey 'take_quizz' (did you mean 'take_quiz'?)",
        where + " check 1: needs a rule: rows, not_null or balanced",
        where + ' check 2 balanced: needs values, a list like values = ["A", "B", "C", "D"]',
        where + " check 2 balanced: needs max_run, a whole number from 1, like max_run = 2",
    ]
