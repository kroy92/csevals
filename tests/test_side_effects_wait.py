"""wait_s on a side-effect check: read the rows again until the rule holds, for what an agent saves after the
chat (like a trigger that sets a ticket's priority). A fake Dataverse answers, and nobody really waits."""

import copy
import time
from types import SimpleNamespace

from dataverse_fakes import ATTEMPT, FINISHED, SHUFFLED, STARTED, TABLE, URL, fake_dataverse, quiz_tables
from test_side_effects_toml import side_effect_problems

from csevals import side_effects

SAVED = "side effect: quiz attempt saved"


def waiting_checks(monkeypatch, wait_s, score_after):
    """The quiz's checks, the first with wait_s, where the attempt's score is saved only after csevals has
    waited score_after times (never when None). Gives back the grades, the waits and the reads."""
    attempt = {"contoso_assessmenttakenid": ATTEMPT, "contoso_score": None, "contoso_percentage": 80}
    asked = fake_dataverse(monkeypatch, quiz_tables([attempt], SHUFFLED))
    slept = []

    def sleep(seconds):
        slept.append(seconds)
        if len(slept) == score_after:
            attempt["contoso_score"] = 8

    clock = SimpleNamespace(sleep=sleep, strftime=time.strftime, gmtime=time.gmtime)
    monkeypatch.setattr(side_effects, "time", clock)
    table = copy.deepcopy(TABLE)
    table["check"][0]["wait_s"] = wait_s
    values = side_effects.learner_values(table, URL, "token-1", "learner@contoso.com")
    return side_effects.check_case(table, URL, "token-1", values, STARTED, FINISHED), slept, asked


def test_a_check_reads_again_until_its_rule_holds(monkeypatch):
    grades, slept, asked = waiting_checks(monkeypatch, 60, 2)
    assert slept == [10, 10]
    reason = "Found 1 row, as expected. (read again for 20 s)"
    assert grades[0] == {"check": SAVED, "result": "pass", "reason": reason}
    assert grades[1]["result"] == "pass"  # the answer key, read once: its check has no wait_s
    assert len(asked) == 5  # the learner, the attempt three times, then the answer key


def test_a_check_gives_up_when_its_time_is_up(monkeypatch):
    grades, slept, asked = waiting_checks(monkeypatch, 30, None)
    assert slept == [10, 10, 10]
    reason = "Expected contoso_score in every row. Found it empty in row 1. (read again for 30 s)"
    assert grades[0] == {"check": SAVED, "result": "fail", "reason": reason}


def test_wait_s_is_a_whole_number_of_seconds():
    table = copy.deepcopy(TABLE)
    table["check"][0]["wait_s"] = 120
    assert side_effect_problems(table) == []
    for wrong in [0, "2 minutes"]:
        table["check"][0]["wait_s"] = wrong
        problem = "agents/quiz/side_effects.toml check 1: wait_s must be a whole number of seconds,"
        assert side_effect_problems(table) == [problem + " like wait_s = 120"]
