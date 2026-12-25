"""Side effects: read-only Dataverse checks, each kept to one case's rows. A fake Dataverse answers them."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests
from dataverse_fakes import (
    ATTEMPT,
    FINISHED,
    LEARNER,
    SHUFFLED,
    STARTED,
    TABLE,
    URL,
    fake_dataverse,
    quiz_tables,
)

from csevals import credentials, dataverse, side_effects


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


def transcript_row(kinds):
    """A conversationtranscript row whose content has one activity of each kind (valueType)."""
    activities = []
    for kind in kinds:
        activities.append({"type": "trace", "valueType": kind, "value": {}})
    return {"content": json.dumps({"activities": activities})}


def test_the_transcript_check_reads_every_row_of_one_chat(monkeypatch):
    # A long chat is split over several rows; all of them count.
    rows = [transcript_row(["ConversationInfo", "IntentRecognition"]), transcript_row(["SessionInfo"])]
    asked = fake_dataverse(monkeypatch, {"conversationtranscripts": rows})
    activities = side_effects.read_transcript(URL, "token-1", "conv-1")

    assert "conversationtranscripts?$select=content&$filter=startswith(name,'conv-1_')" in asked[0]
    found = "Found ConversationInfo, IntentRecognition, SessionInfo."
    assert side_effects.check_transcript(activities, ["IntentRecognition", "SessionInfo"]) == (
        "pass",
        "Expected IntentRecognition, SessionInfo. " + found,
    )
    assert side_effects.check_transcript(activities, ["CSATSurveyResponse"]) == (
        "fail",
        "Expected CSATSurveyResponse. " + found,
    )
    assert side_effects.check_transcript([], ["SessionInfo"]) == ("invalid", side_effects.NO_TRANSCRIPT)
