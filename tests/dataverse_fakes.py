"""A stand-in for Dataverse, so the side-effect tests never call it, and the quiz's made-up rows."""

from pathlib import Path
from types import SimpleNamespace

import requests

from csevals import dataverse, project

QUIZ = project.load_project(Path(__file__).resolve().parent.parent / "examples" / "quiz")["agents"]["quiz"]
TABLE = QUIZ["side_effects"]
URL = "https://org.crm.dynamics.com"
LEARNER = "11111111-1111-1111-1111-111111111111"
ATTEMPT = "22222222-2222-2222-2222-222222222222"
STARTED = 1798020900  # 2026-12-23T10:15:00Z
FINISHED = 1798020990  # 2026-12-23T10:16:30Z
# Ten letters, each 2 or 3 times and never twice in a row, then the short-answer question.
SHUFFLED = ["B", "D", "A", "C", "A", "B", "D", "C", "A", "B", "NA"]


def answer_key(letters):
    """Rows of contoso_assessmentdetails with these right answers, in question order."""
    rows = []
    for number in range(len(letters)):
        rows.append({"contoso_order": number + 1, "contoso_correctanswer": letters[number]})
    return rows


def quiz_tables(attempts, letters):
    """What the fake Dataverse holds: the test learner, the attempts and the answer key."""
    tables = {"systemusers": [{"systemuserid": LEARNER}], "contoso_assessmenttakens": attempts}
    tables["contoso_assessmentdetails"] = answer_key(letters)
    return tables


def refuse(*args, **kwargs):
    """Stands in for every kind of request but GET: side-effect checks must never change anything."""
    raise AssertionError("only GET requests are allowed")


def fake_dataverse(monkeypatch, tables):
    """Stand in for Dataverse: a GET gets the rows of the table it names. Gives back the URLs it was asked."""
    asked = []

    def fake_get(url, headers, timeout):
        assert headers["Authorization"] == "Bearer token-1"
        asked.append(url)
        rows = tables[url.split(dataverse.WEB_API)[1].split("?")[0]]

        def body():
            return {"value": rows}

        return SimpleNamespace(status_code=200, text="", json=body)

    monkeypatch.setattr(requests, "get", fake_get)
    for name in ["post", "put", "patch", "delete", "request"]:
        monkeypatch.setattr(requests, name, refuse)
    return asked
