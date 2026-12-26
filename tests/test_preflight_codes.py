"""The exit codes of a run (exit_codes.py): what each kind of error gives, and which comes first."""

from types import SimpleNamespace

from run_helpers import copy_example, keep_environment

from csevals import cli, exit_codes, journeys, runner

NO_EVENTS = {"events": []}


def test_setup_and_service_problems_come_before_the_agents_failures():
    assert exit_codes.first_to_fix([]) == 0
    assert exit_codes.first_to_fix([0, 1, 1]) == 1
    assert exit_codes.first_to_fix([1, 5, 4]) == 4
    assert exit_codes.first_to_fix([5, 3, 1]) == 3
    assert exit_codes.first_to_fix([4, 2, 3]) == 2
    assert exit_codes.problem_code("timeout: the agent did not finish its reply in time") == 4
    assert exit_codes.problem_code("sign-in: the agent refused the sign-in (401)") == 3
    assert exit_codes.problem_code("something nobody expected") == 3


def test_a_runs_exit_code_comes_from_its_results():
    passed = {"status": "pass", "exit_reason": ""}
    failed = {"status": "fail", "exit_reason": "check failed"}
    assert exit_codes.run_code([passed], False) == 0
    assert exit_codes.run_code([passed, failed], False) == 1
    # A known defect that fails is expected; one that passes fails the run, so the case gets updated.
    assert exit_codes.run_code([{"status": "xfail", "exit_reason": "check failed"}], False) == 0
    assert exit_codes.run_code([{"status": "xpass", "exit_reason": ""}], False) == 1
    errors = {"setup error": 2, "sign-in error": 3, "transport error": 4, "throttled": 4, "judge error": 4}
    errors["budget"] = 5
    for reason in errors:
        error = {"status": "error", "exit_reason": reason}
        assert exit_codes.run_code([failed, error], False) == errors[reason]
    assert exit_codes.run_code([passed], True) == 2  # stopped with Ctrl+C: not every case ran


def journey_ending_with(error):
    """A one-step journey whose send raises error, as a transport raises its problems."""

    def send(chat, activity, timeout_s=None):
        raise error

    transport = SimpleNamespace(send=send)
    return journeys.run_journey({"step": [{"send": "Hi"}]}, {}, transport, {}, [], 1)


def test_the_kind_of_a_transport_problem_decides_the_case_error():
    journey = journey_ending_with(RuntimeError("timeout: the agent did not finish its reply in time"))
    assert journey["problem"] == "timeout"
    assert runner.case_status(journey, NO_EVENTS, [], [], "major")[1] == "transport error"

    journey = journey_ending_with(RuntimeError("sign-in: the agent refused the sign-in (401)"))
    assert runner.case_status(journey, NO_EVENTS, [], [], "major")[1] == "sign-in error"

    # A step that stops on abort_if_text says the test's setup needs fixing.
    setup = {"status": "error", "reason": "step 1 (send): the agent said 'already passed'"}
    assert runner.case_status(setup, NO_EVENTS, [], [], "major")[1] == "setup error"


def test_a_spent_token_budget_is_its_own_error():
    done = {"status": "done", "reason": ""}
    spent = "RuntimeError: The judge token budget is used up: 360 of 250 tokens for this worker."
    metric = {"name": "Quiz flow", "score": None, "passed": False, "error": spent}
    assert runner.case_status(done, NO_EVENTS, [], [metric], "major")[1] == "budget"
    metric["error"] = "RuntimeError: the judge did not answer"
    assert runner.case_status(done, NO_EVENTS, [], [metric], "major")[1] == "judge error"


def test_a_case_without_a_recording_gives_exit_code_2(tmp_path, monkeypatch, capsys):
    keep_environment(monkeypatch)
    folder = copy_example(tmp_path)
    (folder / "agents" / "quiz" / "recordings" / "S2.json").unlink()
    assert cli.main(["run", str(folder), "--case", "S2"]) == 2
    assert "There is no recording for this case" in capsys.readouterr().out
