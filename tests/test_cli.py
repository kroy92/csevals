"""Tests for the csevals command."""

import subprocess
import sys
from importlib.metadata import version

import pytest

import csevals
from csevals import cli


def test_version(capsys):
    assert cli.main(["--version"]) == 0
    assert capsys.readouterr().out.strip() == "csevals " + csevals.__version__


def test_installed_version_matches():
    # pyproject.toml takes the version from csevals/__init__.py
    assert version("csevals") == csevals.__version__


def test_no_command_shows_help(capsys):
    assert cli.main([]) == 2
    assert "selftest" in capsys.readouterr().out


def test_help(capsys):
    assert cli.main(["--help"]) == 0
    assert "selftest" in capsys.readouterr().out


def test_unknown_command(capsys):
    assert cli.main(["fly"]) == 2
    assert "Unknown command: fly" in capsys.readouterr().out


def test_a_character_the_console_cannot_show_does_not_stop_csevals():
    # In a pipe on Windows (like a pipeline's log), Python writes in an old code page that has no arrow.
    code = "from csevals import cli, masking\ncli.main(['--version'])\nmasking.say('score 0.8 \u2192 review')"
    finished = subprocess.run([sys.executable, "-c", code], capture_output=True)
    assert finished.returncode == 0, finished.stderr


def test_selftest_words():
    words = cli.selftest_words(["-k", "cli"])
    assert words[:2] == ["-c", str(cli.FRAMEWORK_FOLDER / "pytest.ini")]
    assert str(cli.FRAMEWORK_FOLDER / "tests") in words
    assert words[-2:] == ["-k", "cli"]


def test_selftest_without_tests_folder(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "FRAMEWORK_FOLDER", tmp_path)  # an empty folder
    assert cli.run_selftest([]) == 2
    assert "No tests folder" in capsys.readouterr().out


def test_selftest_passes_extra_words_to_pytest(monkeypatch):
    seen = []

    def fake_pytest_main(words):
        seen.append(words)
        return 0

    monkeypatch.setattr(pytest, "main", fake_pytest_main)  # csevals selftest loads pytest when it starts
    assert cli.main(["selftest", "-k", "masking"]) == 0
    assert seen[0][-2:] == ["-k", "masking"]
