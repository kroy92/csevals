"""Shared test setup."""

from pathlib import Path

from csevals import journey_steps, settings

# pytester lets a test run a small, separate pytest session (used in test_safety_switches.py).
pytest_plugins = ["pytester"]

# Some tests import the judge modules, which import DeepEval. As in a real run, DeepEval is made quiet first,
# and its files go to the git-ignored .tmp folder instead of the project folder.
settings.quiet_deepeval(Path(__file__).resolve().parent.parent / ".tmp")


def pytest_runtest_setup(item):
    """pytest calls this before each test: every test starts with no message pacing (journey_steps.py)."""
    journey_steps.PACE["gap_s"] = 0
    journey_steps.PACE["last_sent"] = None
