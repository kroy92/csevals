"""Tests for the csevals command, and csevals new (PLAN.md step E2): a new project for every sign-in method,
which csevals check accepts."""

import subprocess
import sys
from importlib.metadata import version

import pytest

import csevals
from csevals import cli, project, settings
from csevals.validate_agent import AUTH_METHODS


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


def test_a_new_project_passes_csevals_check(tmp_path, capsys):
    folder = tmp_path / "demo"
    assert cli.main(["new", str(folder), "--auth", "directline_secret"]) == 0
    assert cli.main(["check", str(folder)]) == 0
    assert "OK: 1 agent, 2 cases, 0 journeys, 1 metric, 0 side-effect checks" in capsys.readouterr().out
    agent = project.load_project(folder)["agents"]["agent"]
    assert agent["settings"]["connection"]["transport"] == "directline"
    assert agent["settings"]["auth"] == {"method": "directline_secret", "secret": "env:AGENT_SECRET"}


def test_every_sign_in_method_makes_a_project_that_checks(tmp_path, capsys):
    for method in AUTH_METHODS:
        folder = tmp_path / method
        assert cli.main(["new", str(folder), "--auth", method]) == 0
        assert cli.main(["check", str(folder)]) == 0, capsys.readouterr().out
        auth = project.load_project(folder)["agents"]["agent"]["settings"]["auth"]
        for key in AUTH_METHODS[method]["needs"]:
            assert auth[key] == "env:AGENT_" + key.upper()


def test_env_example_lists_each_variable_once_and_no_values(tmp_path):
    folder = tmp_path / "demo"
    cli.main(["new", str(folder), "--auth", "app_certificate"])
    example = (folder / ".env.example").read_text(encoding="utf-8")
    names = []
    for line in example.splitlines():
        if not line.startswith("#"):
            assert line.endswith("=")  # a name, never a value
            names.append(line[:-1])
    loaded = project.load_project(folder)
    expected = []
    for name in settings.agent_variables(loaded["agents"]["agent"]) + ["JUDGE_FOUNDRY_URL"]:
        if name not in expected:
            expected.append(name)
    assert sorted(names) == sorted(expected)
    assert ".env" in (folder / ".gitignore").read_text(encoding="utf-8").splitlines()


def test_mistakes_are_refused_and_nothing_is_overwritten(tmp_path, capsys):
    folder = tmp_path / "used"
    folder.mkdir()
    (folder / "notes.txt").write_text("mine", encoding="utf-8")
    assert cli.main(["new", str(folder)]) == 2
    assert sorted(path.name for path in folder.iterdir()) == ["notes.txt"]
    assert cli.main(["new", str(tmp_path / "x"), "--auth", "password"]) == 2
    assert "Unknown sign-in method password. Known: user_device_code" in capsys.readouterr().out
    assert cli.main(["new"]) == 2


def test_the_template_ships_with_the_package():
    # pyproject.toml's package-data must list every template folder, or an installed csevals would lack them.
    folders = []
    for path in cli.TEMPLATE.rglob("*"):
        if path.is_file():
            folders.append(str(path.parent.relative_to(cli.TEMPLATE.parent.parent)).replace("\\", "/"))
    text = (cli.TEMPLATE.parent.parent.parent / "pyproject.toml").read_text(encoding="utf-8")
    for folder in folders:
        assert '"' + folder + '/*"' in text
