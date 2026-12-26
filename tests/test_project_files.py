"""Checks on the files that set up the project: pinned versions, pytest settings, .gitignore."""

import configparser
import json
import tomllib
from pathlib import Path

# packaging is what pip uses to read version rules like ">=1.9.0,<1.10"
from packaging.requirements import Requirement
from packaging.version import Version

FRAMEWORK_FOLDER = Path(__file__).resolve().parent.parent

# Versions from the proof of concept that we must keep.
POC_VERSIONS = {
    "microsoft-agents-copilotstudio-client": "1.9.0",
    "msal": "1.39.0",
    "msal-extensions": "1.3.1",
    "azure-identity": "1.27.0",
    "deepeval": "4.3.1",
    "anthropic": "2.0.0",
    "openai": "3.38.0",
    "pytest": "9.1.1",
    "pytest-xdist": "3.8.0",
    "python-dotenv": "1.2.4",
    "requests": "2.34.2",
}


def normal_name(name):
    """Package names the way pip compares them, e.g. "typing_extensions" -> "typing-extensions"."""
    return name.lower().replace("_", "-").replace(".", "-")


def read_lock(file_name):
    """Read a lock file of "name==version" lines into a dictionary."""
    pins = {}
    for line in (FRAMEWORK_FOLDER / file_name).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line == "" or line.startswith("#"):
            continue
        name, number = line.split("==")
        pins[normal_name(name)] = number
    return pins


def read_pyproject():
    return tomllib.loads((FRAMEWORK_FOLDER / "pyproject.toml").read_text(encoding="utf-8"))


def test_runtime_lock_keeps_the_poc_versions():
    pins = read_lock("requirements.lock.txt")
    for name in POC_VERSIONS:
        assert pins.get(name) == POC_VERSIONS[name], name


def test_runtime_lock_has_no_docs_or_dev_packages():
    pins = read_lock("requirements.lock.txt")
    for name in ["python-docx", "pypdf", "coverage", "ruff", "twine", "csevals"]:
        assert name not in pins, name


def test_version_rules_allow_the_pinned_versions():
    pins = read_lock("requirements.lock.txt")
    for text in read_pyproject()["project"]["dependencies"]:
        rule = Requirement(text)
        assert Version(pins[normal_name(rule.name)]) in rule.specifier, text


def test_dev_lock_only_adds_packages():
    runtime = read_lock("requirements.lock.txt")
    dev = read_lock("requirements-dev.lock.txt")
    for name in ["coverage", "ruff", "twine"]:
        assert name in dev, name
    for name in dev:
        assert name not in runtime, name


def test_pyproject_command_and_dev_tools():
    data = read_pyproject()
    assert data["project"]["scripts"]["csevals"] == "csevals.cli:main"
    assert data["project"]["optional-dependencies"]["dev"] == ["coverage", "pytest", "ruff", "twine"]
    assert data["tool"]["setuptools"]["dynamic"]["version"] == {"attr": "csevals.__version__"}


def test_pytest_ini_is_offline_by_default():
    settings = configparser.ConfigParser()
    settings.read(FRAMEWORK_FOLDER / "pytest.ini", encoding="utf-8")
    addopts = settings["pytest"]["addopts"]
    assert '-m "not live"' in addopts
    assert "-p no:deepeval" in addopts
    assert "--strict-markers" in addopts
    assert "live:" in settings["pytest"]["markers"]
    assert settings["pytest"]["xfail_strict"] == "true"


def test_gitignore():
    lines = (FRAMEWORK_FOLDER / ".gitignore").read_text(encoding="utf-8").splitlines()
    for needed in [".env", ".venv/", ".tmp/", "runs/", "history/", "recordings/", ".deepeval/"]:
        assert needed in lines, needed
    assert ".claude/settings.local.json" in lines


def test_vscode_only_shows_the_tests_folder():
    settings = json.loads((FRAMEWORK_FOLDER / ".vscode" / "settings.json").read_text(encoding="utf-8"))
    assert settings["python.testing.pytestArgs"] == ["tests"]
