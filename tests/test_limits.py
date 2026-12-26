"""[limits] (PLAN.md step D8): message pacing for each worker (journey_steps.py), the cap on workers, and the
cap on chats that write data (cli_run.py). Nothing is called, and nobody really waits."""

from types import SimpleNamespace

from live_fakes import no_waiting
from run_helpers import EXAMPLE, copy_example, keep_environment, set_column

from csevals import cli, cli_run, journey_steps, project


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
