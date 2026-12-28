"""Helpers for the tests that run csevals run: a copy of the quiz example, putting os.environ back, finding
anything a run left unmasked, and made-up sign-in tokens."""

import base64
import csv
import os
import shutil
from pathlib import Path

from csevals import masking, project, results, settings

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
EXAMPLE = EXAMPLES / "quiz"
RUN_VARIABLES = ["CSEVALS_PROJECT", "CSEVALS_RUN_ID", "CSEVALS_AGENTS", "CSEVALS_CASES", "CSEVALS_RUBRIC"]
RUN_VARIABLES = RUN_VARIABLES + ["CSEVALS_MODE"]
# Made-up values for every variable the quiz example uses (its agent, side effects and judge).
QUIZ_VALUES = {
    "COPILOTSTUDIOAGENT__ENVIRONMENTID": "environment-1",
    "COPILOTSTUDIOAGENT__SCHEMANAME": "cr123_quiz",
    "COPILOTSTUDIOAGENT__TENANTID": "tenant-1",
    "COPILOTSTUDIOAGENT__AGENTAPPID": "client-1",
    "QUIZ_TEST_USER": "learner@contoso.com",
    "DATAVERSE_URL": "https://org.crm.dynamics.com",
    "JUDGE_FOUNDRY_URL": "https://judges.services.ai.azure.com",
}


def keep_environment(monkeypatch):
    """A run sets DeepEval's settings and its choices in os.environ. This puts them back after the test."""
    names = list(settings.QUIET_DEEPEVAL) + ["DEEPEVAL_CACHE_FOLDER", "DEEPEVAL_RESULTS_FOLDER"]
    names = names + ["DEEPEVAL_PER_TASK_TIMEOUT_SECONDS_OVERRIDE"]
    names = names + RUN_VARIABLES
    for name in names:
        forget_after_test(monkeypatch, name)


def forget_after_test(monkeypatch, name):
    """Whatever a test sets in this variable is taken out again after it (monkeypatch only puts back what
    setenv saw; delenv of a variable that was never set remembers nothing)."""
    monkeypatch.setenv(name, os.environ.get(name, ""))
    if os.environ[name] == "":
        monkeypatch.delenv(name)


def made_up_token(header, payload):
    """A made-up sign-in token in the shape of a real one: header.payload.signature, each part in base64url.
    It is made from plain text when the tests run: a token-shaped text in a file is flagged by secret
    scanners."""
    parts = []
    for text in [header, payload, "signature"]:
        parts.append(base64.urlsafe_b64encode(text.encode("utf-8")).decode("ascii").rstrip("="))
    return ".".join(parts)


def copy_example(tmp_path, name="quiz"):
    """A copy of an example project, the quiz unless name says another (without earlier runs, and without a
    .env file), that a test may change."""
    folder = tmp_path / name
    # The examples' real .env files hold secrets, which must never be copied into tests.
    shutil.copytree(EXAMPLES / name, folder, ignore=shutil.ignore_patterns("runs", "history", ".env"))
    return folder


def set_column(folder, column, values):
    """Add a column to the example's cases: set_column(folder, "repeats", {"S2": "2"}) repeats S2 twice."""
    path = folder / "agents" / "quiz" / "cases" / "sessions.csv"
    with open(path, encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    with open(path, "w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()) + [column])
        writer.writeheader()
        for row in rows:
            row[column] = values.get(row["case_id"], "")
            writer.writerow(row)


def run_results(folder):
    """The results of the one run in a project folder, by name, like {"quiz-S1-r1": {...}}."""
    runs = list((folder / "runs").iterdir())
    assert len(runs) == 1
    found = {}
    run = results.run_from(project.load_project(folder), runs[0].name)
    for result in results.read_results(run):
        found[results.case_name(result["agent"], result["case_id"], result["repeat"])] = result
    return found


def find_unmasked(text):
    """List what is still showing in text that should be hidden, for example ["GUID", "e-mail"]."""
    found = []
    if masking.GUID.search(text):
        found.append("GUID")
    if masking.TOKEN.search(text):
        found.append("token")
    if masking.EMAIL.search(text):
        found.append("e-mail")
    if masking.KEY_AFTER_AT.search(text):
        found.append("key")
    for value, label in masking.HIDDEN_VALUES:
        if value in text:
            found.append(label)
    return found
