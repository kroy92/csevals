"""Plain pytest must never run live tests, and DeepEval's pytest plugin must stay off."""

from pathlib import Path

FRAMEWORK_FOLDER = Path(__file__).resolve().parent.parent

SAMPLE_TESTS = """
import pytest


def test_offline():
    assert True


@pytest.mark.live
def test_live():
    assert True
"""

# "liev" is a typo for "live"
TYPO_TESTS = """
import pytest


@pytest.mark.liev
def test_typo():
    assert True
"""


def make_sample_project(pytester, test_code):
    """Make a small project in a temporary folder, with our pytest.ini and one test file."""
    pytester.makefile(".ini", pytest=(FRAMEWORK_FOLDER / "pytest.ini").read_text(encoding="utf-8"))
    tests_folder = pytester.mkdir("tests")
    (tests_folder / "test_sample.py").write_text(test_code, encoding="utf-8")


def test_plain_pytest_leaves_live_tests_out(pytester):
    make_sample_project(pytester, SAMPLE_TESTS)
    result = pytester.runpytest()
    result.assert_outcomes(passed=1, deselected=1)


def test_dash_m_live_runs_only_the_live_test(pytester):
    make_sample_project(pytester, SAMPLE_TESTS)
    result = pytester.runpytest("-m", "live", "-v")
    result.assert_outcomes(passed=1, deselected=1)
    result.stdout.fnmatch_lines(["*test_live PASSED*"])


def test_misspelled_marker_is_an_error(pytester):
    # --strict-markers in pytest.ini makes an unknown marker an error
    make_sample_project(pytester, TYPO_TESTS)
    result = pytester.runpytest()
    assert result.ret != 0
    assert "liev" in result.stdout.str()


def test_deepeval_plugin_is_off(pytestconfig):
    assert not pytestconfig.pluginmanager.has_plugin("deepeval")
