"""csevals run: choosing cases, repeats, known defects, workers, the live switch, exit codes and the
[limits] (message pacing for each worker, the cap on workers and on chats that write data). No calls, and
nobody really waits."""

import os
from types import SimpleNamespace

from agent_fakes import no_waiting
from run_helpers import EXAMPLE, copy_example, keep_environment, run_results, set_column

from csevals import cli, cli_run, journey_steps, project, results, runner


def run(folder, words, capsys):
    """csevals run on a folder. Gives back the exit code and what was printed."""
    code = cli.main(["run", str(folder)] + words)
    return code, capsys.readouterr().out


def test_one_case_can_be_chosen(tmp_path, monkeypatch, capsys):
    keep_environment(monkeypatch)
    folder = copy_example(tmp_path)
    code, printed = run(folder, ["--replay", "--case", "S1"], capsys)

    assert list(run_results(folder)) == ["quiz-S1-r1"]
    assert code == 1  # S1 fails no_card_after: the agent showed a card after the result


def test_live_runs_need_csevals_live(monkeypatch, capsys):
    # With the switch on, the preflight comes next: test_preflight.py tests that part.
    monkeypatch.delenv("CSEVALS_LIVE", raising=False)
    code, printed = run(EXAMPLE, ["--live"], capsys)
    assert code == 2
    assert "live runs need CSEVALS_LIVE=1" in printed


def test_a_known_defect_is_an_expected_failure(tmp_path, monkeypatch, capsys):
    keep_environment(monkeypatch)
    folder = copy_example(tmp_path)
    set_column(folder, "known_defect", {"S3": "19 Nov: the quiz starts again after the result"})
    code, printed = run(folder, ["--case", "S3"], capsys)

    assert run_results(folder)["quiz-S3-r1"]["status"] == "xfail"
    assert code == 0  # an expected failure does not fail the run


def test_a_known_defect_that_passes_fails_the_run(tmp_path, monkeypatch, capsys):
    # The defect may be fixed, so the case should be updated.
    keep_environment(monkeypatch)
    folder = copy_example(tmp_path)
    set_column(folder, "known_defect", {"S2": "made up for this test"})
    code, printed = run(folder, ["--case", "S2"], capsys)

    assert run_results(folder)["quiz-S2-r1"]["status"] == "xpass"
    assert code == 1


def test_each_repeat_is_its_own_test(tmp_path, monkeypatch, capsys):
    keep_environment(monkeypatch)
    folder = copy_example(tmp_path)
    set_column(folder, "repeats", {"S2": "2"})
    code, printed = run(folder, ["--case", "S2"], capsys)

    found = run_results(folder)
    assert list(found) == ["quiz-S2-r1", "quiz-S2-r2"]
    assert found["quiz-S2-r2"]["repeat"] == 2
    assert not found["quiz-S2-r1"]["flaky"]  # both repeats passed
    assert code == 0


def run_in_one_second(loaded):
    """Stands in for results.new_run: every run gets the same id, as if they all started in one second."""
    return results.run_from(loaded, "20261223-101500-quiz")


def test_copies_run_in_the_same_second_keep_their_own_results(tmp_path, monkeypatch, capsys):
    keep_environment(monkeypatch)
    monkeypatch.setattr(results, "new_run", run_in_one_second)
    first = copy_example(tmp_path / "first")
    second = copy_example(tmp_path / "second")
    run(first, ["--case", "S1"], capsys)
    run(second, ["--case", "S2"], capsys)

    assert list(run_results(first)) == ["quiz-S1-r1"]
    assert list(run_results(second)) == ["quiz-S2-r1"]


def test_flaky_means_some_repeats_passed_and_some_failed():
    assert results.is_flaky(["pass", "fail"])
    assert results.is_flaky(["xpass", "xfail"])
    assert not results.is_flaky(["pass", "pass"])
    assert not results.is_flaky(["pass", "error"])  # an error is not the agent's doing


def test_workers_share_one_run(tmp_path, monkeypatch, capsys):
    keep_environment(monkeypatch)
    folder = copy_example(tmp_path)
    code, printed = run(folder, ["-n", "2", "--rubric", "R1 Quiz flow"], capsys)

    assert list(run_results(folder)) == ["quiz-S1-r1", "quiz-S2-r1", "quiz-S3-r1"]
    assert code == 1


def test_mistakes_in_what_was_asked_give_exit_code_2(tmp_path, monkeypatch, capsys):
    keep_environment(monkeypatch)
    code, printed = run(copy_example(tmp_path), ["--case", "S9"], capsys)
    assert code == 2
    assert "No case matches" in printed

    assert cli_run.read_options(["--case"])[1] == "--case needs a value"
    assert cli_run.read_options([str(EXAMPLE), "--fast"])[1] == "Unknown option: --fast"
    assert cli_run.read_options([])[1] == "Which project? Give its folder."


def test_cases_are_chosen_by_agent_case_and_rubric():
    loaded = project.load_project(EXAMPLE)

    def names(agents, case_ids, rubric):
        found = []
        for item in cli_run.selected_cases(loaded, agents, case_ids, rubric):
            found.append(item["name"])
        return found

    sessions = ["quiz-S1-r1", "quiz-S2-r1", "quiz-S3-r1"]
    single_turn = ["quiz-RT01-r1", "quiz-RT03-r1", "quiz-SC02-r1"]
    single_turn = single_turn + ["quiz-SA01-r1", "quiz-SC07-r1", "quiz-SC05-r1"]
    assert names([], [], "") == sessions + single_turn  # cases files in name order, rows in file order
    assert names(["quiz"], ["S1", "S3"], "") == ["quiz-S1-r1", "quiz-S3-r1"]
    assert names(["another agent"], [], "") == []
    assert names([], [], "R1 Quiz flow") == sessions
    assert names([], [], "R8 Entry routing") == ["quiz-RT01-r1", "quiz-RT03-r1", "quiz-SC02-r1"]
    assert names([], [], "R2") == []


def test_after_ctrl_c_the_finished_cases_are_reported(tmp_path, monkeypatch, capsys):
    keep_environment(monkeypatch)
    folder = copy_example(tmp_path)
    run_case = runner.run_case
    played = []

    def stopped_at_the_second_case(run, agent, case, judge, custom, repeat):
        played.append(case["case_id"])
        if len(played) == 2:
            raise KeyboardInterrupt()  # what Python raises when someone presses Ctrl+C
        return run_case(run, agent, case, judge, custom, repeat)

    monkeypatch.setattr(runner, "run_case", stopped_at_the_second_case)
    code, printed = run(folder, ["--case", "S2", "--case", "S3"], capsys)

    assert code == 2  # not every case ran
    assert "Stopped with Ctrl+C. The reports show the cases that finished." in printed
    assert list(run_results(folder)) == ["quiz-S2-r1"]
    summary = list(folder.glob("runs/*/share/summary.md"))[0].read_text(encoding="utf-8")
    assert "PASS 1 · FAIL 0" in summary


def test_each_worker_paces_its_share_of_the_messages(monkeypatch):
    clock = no_waiting(monkeypatch)
    journey_steps.start_pacing({"max_messages_per_minute": 8}, 1)
    assert journey_steps.PACE["gap_s"] == 7.5  # one worker: 60 seconds / 8 messages
    journey_steps.start_pacing({"max_messages_per_minute": 8}, 2)
    assert journey_steps.PACE["gap_s"] == 15  # two workers share the 8 a minute
    journey_steps.pace()  # the first message goes at once
    journey_steps.pace()  # the next waits the whole gap (the made-up clock stands still)
    assert clock["waited"] == [15]

    journey_steps.start_pacing({}, 1)
    journey_steps.pace()
    journey_steps.pace()
    assert clock["waited"] == [15]  # no limit, no waiting


def test_only_messages_are_paced(monkeypatch):
    clock = no_waiting(monkeypatch)
    journey_steps.start_pacing({"max_messages_per_minute": 6}, 1)  # 10 seconds apart
    sent = []

    def send(chat, activity, timeout_s):
        sent.append(activity["type"])
        return []

    talk = {"transport": SimpleNamespace(send=send), "chat": {}, "turns": []}
    journey_steps.send_turn(talk, "open", {"type": "event", "name": "startConversation"}, {})
    journey_steps.send_turn(talk, "first", {"type": "message", "text": "Hi"}, {})
    clock["now"] = clock["now"] + 4  # the agent took 4 seconds to answer
    journey_steps.send_turn(talk, "second", {"type": "message", "text": "Next"}, {})
    journey_steps.send_turn(talk, "card", {"type": "invoke", "name": "adaptiveCard/action"}, {})
    assert clock["waited"] == [6]  # only the second message waited: the 10 s gap less the 4 s gone
    assert sent == ["event", "message", "message", "invoke"]


def test_workers_never_go_over_max_parallel_chats(tmp_path, monkeypatch):
    assert cli_run.workers_allowed({"max_parallel_chats": 3}, "5") == 3
    assert cli_run.workers_allowed({"max_parallel_chats": 3}, "2") == 2
    assert cli_run.workers_allowed({"max_parallel_chats": 3}, "auto") == 3
    assert cli_run.workers_allowed({}, "auto") == os.cpu_count()  # no limit: one worker per processor

    # On a computer with 2 processors, like a hosted pipeline agent, auto is still the project's limit.
    def two_processors():
        return 2

    monkeypatch.setattr(cli_run.os, "cpu_count", two_processors)
    assert cli_run.workers_allowed({"max_parallel_chats": 3}, "auto") == 3
    assert cli_run.workers_allowed({}, "auto") == 2
    assert cli_run.workers_allowed({"max_parallel_chats": 3}, "") == 1  # without -n, one at a time
    assert cli_run.workers_allowed({}, "5") == 5
    assert cli_run.workers_allowed({}, "0") == 1

    # The quiz example allows 3 chats at once, so a run asked for 5 workers gets 3.
    keep_environment(monkeypatch)
    folder = copy_example(tmp_path)
    asked = []

    def fake_run_cases(loaded, run, chosen, workers):
        asked.append(workers)

    monkeypatch.setattr(cli_run, "run_cases", fake_run_cases)
    cli.main(["run", str(folder), "--replay", "-n", "5"])
    assert asked == [3]
    assert cli_run.read_options([str(folder), "-n", "many"])[1] == "-n needs a number of workers, or auto"


def test_a_case_writes_data_by_its_column_or_its_journey():
    quiz = project.load_project(EXAMPLE)["agents"]["quiz"]  # its take_quiz journey says what it writes
    assert cli_run.writes(quiz, {"case_id": "W1", "message": "Hi", "writes": "yes"})  # the column says so
    assert not cli_run.writes(quiz, {"case_id": "W2", "message": "Hi"})  # one message, no writing journey
    assert cli_run.writes(quiz, {"case_id": "W3", "journey": "take_quiz"})
    assert cli_run.writes(quiz, {"case_id": "W4"})  # no journey and no message: the default, take_quiz


def test_too_many_chats_that_write_data_are_refused(tmp_path, monkeypatch, capsys):
    # Every quiz case takes the quiz, which saves an attempt, and the example allows 3 such chats a run.
    keep_environment(monkeypatch)
    monkeypatch.setenv("CSEVALS_LIVE", "1")
    folder = copy_example(tmp_path)
    assert cli.main(["run", str(folder), "--live"]) == 3  # 3 are allowed: on to the preflight (no variables)
    set_column(folder, "repeats", {"S1": "2"})
    assert cli.main(["run", str(folder), "--live"]) == 2
    expected = "These choices make 4 chats that write data, more than [limits] max_write_cases_per_run = 3."
    assert expected in capsys.readouterr().out
