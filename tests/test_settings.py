"""Tests for settings: env: values, the .env file, and keeping DeepEval quiet and local."""

import os
import subprocess
import sys

import pytest

from csevals import masking, settings


def setup_function():
    masking.start_fresh()


def test_plain_text_is_returned_as_it_is():
    assert settings.get_value("Prod") == "Prod"


def test_env_value_is_read(monkeypatch):
    monkeypatch.setenv("CSEVALS_TEST_SCHEMA", "cr123_faqAgent")
    assert settings.get_value("env:CSEVALS_TEST_SCHEMA") == "cr123_faqAgent"


def test_missing_variable_is_named(monkeypatch):
    monkeypatch.delenv("CSEVALS_TEST_MISSING", raising=False)
    with pytest.raises(ValueError) as error:
        settings.get_value("env:CSEVALS_TEST_MISSING")
    assert "CSEVALS_TEST_MISSING is not set" in str(error.value)


def test_empty_variable_is_named_but_not_shown(monkeypatch):
    monkeypatch.setenv("CSEVALS_TEST_EMPTY", "   ")
    with pytest.raises(ValueError) as error:
        settings.get_value("env:CSEVALS_TEST_EMPTY")
    assert str(error.value) == "The environment variable CSEVALS_TEST_EMPTY is empty."


def test_secret_is_hidden_once_it_is_read(monkeypatch):
    monkeypatch.setenv("CSEVALS_TEST_SECRET", "dl-secret-123")
    assert settings.get_secret("env:CSEVALS_TEST_SECRET") == "dl-secret-123"
    assert masking.mask_text("the secret is dl-secret-123") == "the secret is <secret>"


def test_env_file_is_read_but_does_not_overwrite(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("CSEVALS_TEST_A=from-file\nCSEVALS_TEST_B=from-file\n", encoding="utf-8")
    monkeypatch.delenv("CSEVALS_TEST_A", raising=False)
    monkeypatch.setenv("CSEVALS_TEST_B", "from-pipeline")

    assert settings.load_env_file(tmp_path) is True
    assert os.environ["CSEVALS_TEST_A"] == "from-file"
    assert os.environ["CSEVALS_TEST_B"] == "from-pipeline"  # a value already set wins

    # load_dotenv set this variable for real, so remove it again.
    del os.environ["CSEVALS_TEST_A"]


def test_no_env_file_is_fine(tmp_path):
    assert settings.load_env_file(tmp_path) is False


def test_upload_key_stops_the_run(monkeypatch):
    monkeypatch.setenv("CONFIDENT_API_KEY", "anything")
    assert "CONFIDENT_API_KEY is set" in settings.upload_problem()

    monkeypatch.delenv("CONFIDENT_API_KEY")
    assert settings.upload_problem() == ""


# Runs in a separate Python, because DeepEval reads its switches when it is first imported.
DEEPEVAL_SCRIPT = """
import sys
from pathlib import Path

from csevals import settings

settings.quiet_deepeval(Path(sys.argv[1]))

from deepeval import evaluate
from deepeval.metrics import ExactMatchMetric
from deepeval.test_case import LLMTestCase

case = LLMTestCase(input="2 + 2", actual_output="4", expected_output="4")
evaluate(test_cases=[case], metrics=[ExactMatchMetric()])
"""


def test_deepeval_writes_no_files(tmp_path):
    # Run a real (offline) DeepEval evaluation from an empty project folder. DeepEval's own files would hold
    # the chats unmasked, even with a results folder set outside csevals.
    project_folder = tmp_path / "project"
    private_folder = tmp_path / "private"
    project_folder.mkdir()
    environment = dict(os.environ)
    environment.pop("CONFIDENT_API_KEY", None)
    environment["DEEPEVAL_RESULTS_FOLDER"] = str(tmp_path / "results")
    environment["PYTHONUTF8"] = "1"

    finished = subprocess.run(
        [sys.executable, "-c", DEEPEVAL_SCRIPT, str(private_folder)],
        cwd=project_folder,
        env=environment,
        capture_output=True,
        encoding="utf-8",  # DeepEval prints UTF-8; Windows would otherwise read it as cp1252
        timeout=300,
    )

    assert finished.returncode == 0, finished.stderr[-2000:]
    assert list(project_folder.iterdir()) == []
    assert not (private_folder / "deepeval").exists()
    assert not (tmp_path / "results").exists()
