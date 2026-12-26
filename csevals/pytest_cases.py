"""The one pytest test behind "csevals run": one test per chosen case and repeat, named like quiz-S1-r1.

csevals run puts the project folder, the run id and the choices in the environment (CSEVALS_...), then runs
pytest on this file, with -n for parallel workers. Each worker is a process that reads the same environment,
so all of them write into the same run.
"""

import os

import pytest

from csevals import checks_custom, limits, masking, project, results, selection, settings
from csevals.validate_cases import split_list, text_in

# The project and the run, set up once in each process (each pytest worker is a process).
SETUP = {}


def set_up():
    """Load the project and run named in the environment, make DeepEval quiet, start the judge ledger."""
    # Run ids only go down to the second, so the folder is part of the key: the framework's own tests run
    # several copies of a project in one process, sometimes in the same second.
    key = os.environ["CSEVALS_PROJECT"] + " " + os.environ["CSEVALS_RUN_ID"]
    if SETUP.get("key") == key:
        return SETUP
    loaded = project.load_project(os.environ["CSEVALS_PROJECT"])
    run = results.run_from(loaded, os.environ["CSEVALS_RUN_ID"])
    run["live"] = os.environ.get("CSEVALS_MODE") == "live"
    settings.quiet_deepeval(run["private"])
    from csevals import judges  # judges imports DeepEval, so only now that it is quiet

    max_tokens = loaded["settings"].get("judge", {}).get("max_tokens_per_run")
    judges.start_ledger(max_tokens, run["private"] / "judge_calls")
    limits.start_pacing(loaded["settings"].get("limits", {}))
    # How long DeepEval gives one metric on one chat. Its own limit (about 3 minutes) is too short for a judge
    # that thinks hard about a long chat; the proof of concept used 1200 seconds.
    timeout = loaded["settings"].get("judge", {}).get("metric_timeout_s")
    if timeout is not None:
        os.environ["DEEPEVAL_PER_TASK_TIMEOUT_SECONDS_OVERRIDE"] = str(timeout)

    for name in loaded["agents"]:
        masking.hide_names(loaded["agents"][name])
    SETUP["key"] = key
    SETUP["project"] = loaded
    SETUP["run"] = run
    SETUP["custom"] = {}
    return SETUP


def pytest_generate_tests(metafunc):
    """pytest calls this to make the tests: one per chosen case and repeat."""
    setup = set_up()
    agents = split_list(os.environ.get("CSEVALS_AGENTS", ""))
    case_ids = split_list(os.environ.get("CSEVALS_CASES", ""))
    rubric = os.environ.get("CSEVALS_RUBRIC", "")
    chosen = selection.selected_cases(setup["project"], agents, case_ids, rubric)
    names = []
    for item in chosen:
        names.append(item["name"])
    metafunc.parametrize("item", chosen, ids=names)


def test_case(item, request):
    """Play one repeat of a case. It fails when the case did not pass; a known defect is expected to fail."""
    setup = set_up()
    from csevals import judges, runner

    agent = setup["project"]["agents"][item["agent"]]
    known = text_in(item["case"], "known_defect")
    if known != "":
        # strict: if the known defect stops failing, pytest reports it, so the case can be updated.
        marker = pytest.mark.xfail(strict=True, raises=AssertionError, reason="known defect: " + known)
        request.applymarker(marker)
    if agent["name"] not in setup["custom"]:
        setup["custom"][agent["name"]] = checks_custom.load_custom_checks(agent["folder"])

    custom = setup["custom"][agent["name"]]
    # A live chat is scored by the project's judge, a new one for each case as in the proof of concept: its
    # async parts belong to one event loop, and each case is scored in a new one (the chat's asyncio.run
    # calls end the last). A replay uses the scores saved with its recording.
    judge = None
    if setup["run"]["live"]:
        judge = judges.make_judge(setup["project"]["settings"])
    result = runner.run_case(setup["run"], agent, item["case"], judge, custom, item["repeat"])
    reason = result["exit_reason"] + ": " + result["reason"]
    if result["status"] == "error":
        raise RuntimeError(reason)
    assert result["status"] == "pass" or result["status"] == "xpass", reason
