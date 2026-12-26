"""Side effects (side_effects.py): read-only Dataverse checks, each kept to one case's rows, the rules a
check can give, the mistakes csevals check finds in side_effects.toml, and wait_s. A fake Dataverse answers,
and nobody really waits."""

import copy
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests
from dataverse_fakes import (
    ATTEMPT,
    FINISHED,
    LEARNER,
    QUIZ,
    SHUFFLED,
    STARTED,
    TABLE,
    URL,
    answer_key,
    fake_dataverse,
    quiz_tables,
)

from csevals import credentials, dataverse, side_effects, validate_side_effects
from csevals.side_effects import grade_rows


def quiz_checks(monkeypatch, tables):
    """The quiz's side-effect checks for one case, against a fake Dataverse. Gives back grades and URLs."""
    asked = fake_dataverse(monkeypatch, tables)
    values = side_effects.learner_values(TABLE, URL, "token-1", "learner@contoso.com")
    return side_effects.check_case(TABLE, URL, "token-1", values, STARTED, FINISHED), asked


def test_every_query_keeps_to_the_learner_and_the_case_window(monkeypatch):
    attempt = {"contoso_assessmenttakenid": ATTEMPT, "contoso_score": 2, "contoso_percentage": 20}
    grades, asked = quiz_checks(monkeypatch, quiz_tables([attempt], SHUFFLED))

    saved = {"check": "side effect: quiz attempt saved", "result": "pass"}
    saved["reason"] = "Found 1 row, as expected."
    shuffled = {"check": "side effect: answer key shuffled", "result": "pass"}
    shuffled["reason"] = "Found 11 rows, as expected."
    assert grades == [saved, shuffled]
    lookup, attempts, details = asked
    assert "systemusers?$select=systemuserid&$filter=domainname eq 'learner@contoso.com'" in lookup
    assert "_createdby_value eq " + LEARNER in attempts
    assert "createdon ge 2026-12-23T10:15:00Z and createdon le 2026-12-23T10:16:30Z" in attempts
    assert "_contoso_assessmenttakenid_value eq " + ATTEMPT in details  # the attempt found just before
    for url in asked:
        assert url.startswith(URL + "/api/data/v9.2/")


def test_dataverse_only_ever_sends_get_requests():
    source = Path(dataverse.__file__).read_text(encoding="utf-8")
    assert source.count("requests.") == 1
    assert source.count("requests.get(") == 1


def test_no_saved_attempt_fails_and_its_answer_key_cannot_be_checked(monkeypatch):
    grades, asked = quiz_checks(monkeypatch, quiz_tables([], SHUFFLED))

    assert grades[0]["result"] == "fail"
    assert grades[0]["reason"] == "Expected 1 row. Found 0 rows."
    assert grades[1]["result"] == "invalid"
    assert grades[1]["reason"].startswith("Expected {attempt.contoso_assessmenttakenid} from an earlier")
    assert len(asked) == 2  # the answer key was never read


def test_an_attempt_without_a_score_fails(monkeypatch):
    attempt = {"contoso_assessmenttakenid": ATTEMPT, "contoso_score": None, "contoso_percentage": 20}
    grades, asked = quiz_checks(monkeypatch, quiz_tables([attempt], SHUFFLED))

    assert grades[0]["result"] == "fail"
    assert grades[0]["reason"] == "Expected contoso_score in every row. Found it empty in row 1."


def test_a_missing_test_user_is_a_setup_problem(monkeypatch):
    tables = quiz_tables([], [])
    tables["systemusers"] = []
    fake_dataverse(monkeypatch, tables)
    with pytest.raises(ValueError) as caught:
        side_effects.learner_values(TABLE, URL, "token-1", "learner@contoso.com")
    assert str(caught.value) == "Expected the test user once in Dataverse. Found 0 rows in systemusers."

    tables["systemusers"] = [{"systemuserid": LEARNER}, {"systemuserid": ATTEMPT}]
    with pytest.raises(ValueError) as caught:
        side_effects.learner_values(TABLE, URL, "token-1", "learner@contoso.com")
    assert str(caught.value) == "Expected the test user once in Dataverse. Found 2 rows in systemusers."


def test_a_refused_read_names_the_table_and_gives_dataverses_message(monkeypatch):
    refused = '{"error":{"message":"The user is missing the prvReadcontoso_assessmenttaken privilege"}}'

    def fake_get(url, headers, timeout):
        return SimpleNamespace(status_code=403, text=refused)

    monkeypatch.setattr(requests, "get", fake_get)
    with pytest.raises(ValueError) as caught:
        dataverse.read_rows(URL, "token-1", "contoso_assessmenttakens?$top=1")
    assert str(caught.value) == "Dataverse answered 403 when reading contoso_assessmenttakens: " + refused


def test_sign_in_asks_for_a_token_for_this_dataverse(monkeypatch):
    monkeypatch.setenv("DATAVERSE_URL", URL + "/")
    monkeypatch.setenv("COPILOTSTUDIOAGENT__TENANTID", "tenant-1")
    # The quiz signs in with the Azure CLI account of the agent's tenant.
    assert credentials.credential_for(TABLE).subscription == "tenant-1"

    scopes = []

    def fake_get_token(scope):
        scopes.append(scope)
        return SimpleNamespace(token="token-1")

    def fake_credential_for(table):
        return SimpleNamespace(get_token=fake_get_token)

    monkeypatch.setattr(credentials, "credential_for", fake_credential_for)
    assert dataverse.sign_in(TABLE) == (URL, "token-1")
    assert scopes == [URL + "/.default"]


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


SAVED = "side effect: quiz attempt saved"


def waiting_checks(monkeypatch, wait_s, score_after):
    """The quiz's checks, the first with wait_s, where the attempt's score is saved only after csevals has
    waited score_after times (never when None). Gives back the grades, the waits and the reads."""
    attempt = {"contoso_assessmenttakenid": ATTEMPT, "contoso_score": None, "contoso_percentage": 80}
    asked = fake_dataverse(monkeypatch, quiz_tables([attempt], SHUFFLED))
    slept = []

    def sleep(seconds):
        slept.append(seconds)
        if len(slept) == score_after:
            attempt["contoso_score"] = 8

    clock = SimpleNamespace(sleep=sleep, strftime=time.strftime, gmtime=time.gmtime)
    monkeypatch.setattr(side_effects, "time", clock)
    table = copy.deepcopy(TABLE)
    table["check"][0]["wait_s"] = wait_s
    values = side_effects.learner_values(table, URL, "token-1", "learner@contoso.com")
    return side_effects.check_case(table, URL, "token-1", values, STARTED, FINISHED), slept, asked


def test_a_check_reads_again_until_its_rule_holds(monkeypatch):
    grades, slept, asked = waiting_checks(monkeypatch, 60, 2)
    assert slept == [10, 10]
    reason = "Found 1 row, as expected. (read again for 20 s)"
    assert grades[0] == {"check": SAVED, "result": "pass", "reason": reason}
    assert grades[1]["result"] == "pass"  # the answer key, read once: its check has no wait_s
    assert len(asked) == 5  # the learner, the attempt three times, then the answer key


def test_a_check_gives_up_when_its_time_is_up(monkeypatch):
    grades, slept, asked = waiting_checks(monkeypatch, 30, None)
    assert slept == [10, 10, 10]
    reason = "Expected contoso_score in every row. Found it empty in row 1. (read again for 30 s)"
    assert grades[0] == {"check": SAVED, "result": "fail", "reason": reason}


def test_wait_s_is_a_whole_number_of_seconds():
    table = copy.deepcopy(TABLE)
    table["check"][0]["wait_s"] = 120
    assert side_effect_problems(table) == []
    for wrong in [0, "2 minutes"]:
        table["check"][0]["wait_s"] = wrong
        problem = "agents/quiz/side_effects.toml check 1: wait_s must be a whole number of seconds,"
        assert side_effect_problems(table) == [problem + " like wait_s = 120"]
