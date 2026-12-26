"""csevals builtin-eval (builtin_eval.py): Copilot Studio's own evaluation through the Power Platform API,
with a fake API and a fake Dataverse, so nothing reaches Microsoft. The answers have the shapes the real API
gave for CSE-Policy (examples/policy)."""

import json
from types import SimpleNamespace

import requests
from run_helpers import copy_example, keep_environment
from sign_in_fakes import TEST_USER, fake_msal, signed_in_as

from csevals import builtin_eval, cli

QUESTION = "How long does a customer have to cancel an online order?"
EXPECTED = "A customer has 14 days after receiving the item to tell the shop."
# Each test case's row in Dataverse (botcomponents). YAML quotes a value with a "'" in it, doubling the "'".
CASE_DATA = "kind: EvaluationData\nrows:\n  - source: Imported\n"
CASE_DATA = CASE_DATA + "    expectedOutput: " + EXPECTED + "\n    input: " + QUESTION + "\n"
ROWS = {
    "case-1": {"name": QUESTION, "data": CASE_DATA},
    "case-2": {
        "name": "What's the capital of France?",
        "data": "rows:\n  - input: 'What''s the capital of France?'\n",
    },
}
PASSED = {"status": "Pass", "data": {"score": "75"}, "aiResultReason": "Both give the same 14 days."}
ABSTAINED = {"status": "Fail", "data": {"abstention": "Yes", "relevance": "NA"}}
NO_EXPECTED = {"status": "Error", "errorReason": "ExpectedOutputIsNullOrEmpty"}
FIRST = {"testCaseId": "case-1", "metricsResults": [{"type": "CompareMeaning", "result": PASSED}]}
SECOND = {"testCaseId": "case-2", "metricsResults": [{"type": "GeneralQuality", "result": ABSTAINED}]}
SECOND["metricsResults"].append({"type": "CompareMeaning", "result": NO_EXPECTED})
FINISHED = {"state": "Completed", "testCasesResults": [FIRST, SECOND]}


def answer_with(body):
    """A fake HTTP answer whose JSON is body."""

    def json_of():
        return body

    return SimpleNamespace(status_code=200, text="{}", json=json_of)


def fake_service(monkeypatch):
    """A fake evaluation API and Dataverse. Gives back what the API was sent: [method, address, body]."""
    sent = []
    answers = {"testsets": {"value": [{"id": "set-1", "displayName": "csevals parity"}]}}
    answers["testsets/set-1/run"] = {"runId": "run-1", "state": "Queued"}
    polls = [{"state": "InProgress"}, FINISHED]

    def request(method, address, headers, json, timeout):
        sent.append([method, address, json])
        path = address.split("/api/makerevaluation/")[1].split("?")[0]
        if path == "testruns/run-1":
            return answer_with(polls.pop(0))
        return answer_with(answers[path])

    def sign_in(table):
        return ["https://org.crm.dynamics.com", "made-up-token"]

    def read_rows(url, token, query):
        return [ROWS[query.split(" eq ")[1]]]

    fake_requests = SimpleNamespace(request=request, RequestException=requests.RequestException)
    monkeypatch.setattr(builtin_eval, "requests", fake_requests)
    monkeypatch.setattr(builtin_eval, "dataverse", SimpleNamespace(sign_in=sign_in, read_rows=read_rows))
    monkeypatch.setattr(builtin_eval, "WAIT_S", 0)
    return sent


def policy_copy(monkeypatch, tmp_path):
    """A copy of the policy example, with made-up values for its builtin-eval settings."""
    keep_environment(monkeypatch)
    folder = copy_example(tmp_path, "policy")
    for name in ["POLICY_ENVIRONMENT_ID", "POLICY_BOT_ID", "POLICY_TENANT_ID", "POLICY_EVAL_CLIENT_ID"]:
        monkeypatch.setenv(name, "made-up-" + name.lower())
    monkeypatch.setenv("POLICY_MAKER", TEST_USER)
    monkeypatch.setenv("POLICY_DATAVERSE_URL", "https://org.crm.dynamics.com")
    monkeypatch.setenv("POLICY_TOKEN_ENDPOINT", "https://example.com/token")
    return folder


def test_a_test_set_run_becomes_a_csevals_run(monkeypatch, tmp_path, capsys):
    folder = policy_copy(monkeypatch, tmp_path)
    fake_msal(monkeypatch, [TEST_USER], signed_in_as(TEST_USER))
    sent = fake_service(monkeypatch)
    monkeypatch.setenv("CSEVALS_LIVE", "1")
    words = ["builtin-eval", str(folder), "--agent", "policy", "--testset", "csevals parity", "--live"]
    assert cli.main(words) == 0

    # The test set found by its name, run on the draft agent, then read until it finished.
    assert sent[1][0] == "POST" and sent[1][2]["runOnPublishedBot"] is False
    assert (
        "/bots/made-up-policy_bot_id/api/makerevaluation/testsets/set-1/run?api-version=2024-10-01"
        in sent[1][1]
    )
    assert len(sent) == 4
    run_folder = list((folder / "runs").iterdir())[0]
    first = json.loads((run_folder / "share" / "results" / "builtin-Q1-r1.json").read_text(encoding="utf-8"))
    second = json.loads((run_folder / "share" / "results" / "builtin-Q2-r1.json").read_text(encoding="utf-8"))
    assert (
        first["question"] == QUESTION and first["expected_answer"] == EXPECTED and first["status"] == "pass"
    )
    assert first["grades"][0]["reason"] == "Both give the same 14 days.; score 75"
    # The question comes from the test case's row; a method's Error is an error, not the agent's failure.
    assert second["question"] == "What's the capital of France?" and second["status"] == "error"
    assert second["grades"][1]["reason"] == "error ExpectedOutputIsNullOrEmpty"
    assert "built-in evaluation run (Completed)" in (run_folder / "share" / "run.json").read_text(
        encoding="utf-8"
    )


def test_builtin_eval_needs_live_and_its_settings(monkeypatch, tmp_path, capsys):
    folder = policy_copy(monkeypatch, tmp_path)
    monkeypatch.delenv("CSEVALS_LIVE", raising=False)
    assert cli.main(["builtin-eval", str(folder), "--agent", "policy", "--testset", "x", "--live"]) == 2
    assert "needs --live and CSEVALS_LIVE=1" in capsys.readouterr().out
    assert cli.main(["builtin-eval", str(folder), "--testset", "x"]) == 2
    assert "Give the project folder and --agent." in capsys.readouterr().out

    agent_file = folder / "agents" / "policy" / "agent.toml"
    text = agent_file.read_text(encoding="utf-8").replace('bot_id = "env:POLICY_BOT_ID"\n', "")
    agent_file.write_text(
        text.replace('user = "env:POLICY_MAKER"', 'user = "maker@contoso.com"'), encoding="utf-8"
    )
    assert cli.main(["check", str(folder)]) == 2
    printed = capsys.readouterr().out
    assert "agents/policy/agent.toml [builtin_eval]: csevals builtin-eval needs bot_id" in printed
    assert "[builtin_eval]: 'user' must be written as env:NAME" in printed


def test_export_writes_the_one_message_cases_as_a_test_set(monkeypatch, tmp_path, capsys):
    folder = policy_copy(monkeypatch, tmp_path)
    exported = tmp_path / "testset.csv"
    assert cli.main(["builtin-eval", str(folder), "--agent", "policy", "--export", str(exported)]) == 0
    lines = exported.read_text(encoding="utf-8").splitlines()
    # The import takes only these two columns, and every value in quotes.
    assert lines[0] == '"question","expectedResponse"'
    assert lines[1].startswith(
        '"How long does a customer have to cancel an online order?","A customer has 14 days'
    )
    assert lines[4] == '"What is the capital of France?",""'
    assert len(lines) == 5
