"""Copilot Studio's own evaluation (the Evaluate tab), run through the Power Platform API (PLAN.md D9).

Microsoft documents the API in "Automate agent evaluations with Power Platform API". csevals finds the agent's
test set by its name, starts a run, reads the run every 20 seconds until it has finished, and reads its
results. The results give each test case's id and each method's result, but not the question: that is in the
test case's own row in Dataverse (botcomponents), which csevals only reads. Each test case becomes a row like
the ones builtin_import.read_export reads from the Evaluate tab's export, so the run joins the report and the
trend the same way. The settings are in agent.toml [builtin_eval].
"""

import time

import requests

from csevals import dataverse, settings
from csevals.transport_problems import problem_of_status

API = "https://api.powerplatform.com/copilotstudio/environments/"
API_VERSION = "?api-version=2024-10-01"
SCOPE = "https://api.powerplatform.com/.default"
FINISHED = ["Completed", "Failed", "Abandoned", "Cancelled", "Deleted"]
WAIT_S = 20
MOST_WAITS = 90  # 30 minutes


def maker_of(agent):
    """The made-up agent that auth_user signs the maker in with, from agent.toml [builtin_eval]."""
    table = agent["settings"]["builtin_eval"]
    auth = {"method": "user_device_code", "tenant_id": table["tenant_id"], "client_id": table["client_id"]}
    auth["user"] = table["user"]
    return {"name": agent["name"] + "-builtin-eval", "settings": {"auth": auth, "connection": {}}}


def ask(agent, token, method, path, body):
    """One request to the agent's evaluation API. Gives back its JSON answer; a problem is a RuntimeError."""
    table = agent["settings"]["builtin_eval"]
    environment = settings.get_value(table["environment_id"])
    address = API + environment + "/bots/" + settings.get_value(table["bot_id"]) + "/api/makerevaluation/"
    address = address + path + API_VERSION
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
    try:
        answer = requests.request(method, address, headers=headers, json=body, timeout=60)
    except requests.RequestException as error:
        raise RuntimeError("connection: could not reach the evaluation API") from error
    if answer.status_code >= 300:
        kind, words = problem_of_status(answer.status_code)
        raise RuntimeError(kind + ": the evaluation API: " + words + ": " + answer.text[:300])
    if answer.text.strip() == "":
        return {}
    return answer.json()


def find_testset(agent, token, name):
    """The id of the agent's test set with this name. A ValueError names the test sets there are."""
    names = []
    for testset in ask(agent, token, "GET", "testsets", None).get("value", []):
        if testset.get("displayName") == name:
            return testset["id"]
        names.append(str(testset.get("displayName")))
    raise ValueError("the agent has no test set '" + name + "' (its test sets: " + ", ".join(names) + ")")


def run_testset(agent, token, testset_id, published):
    """Start a run of the test set, on the draft or the published agent, and give it back once finished."""
    body = {"runOnPublishedBot": published, "evaluationRunName": "csevals " + time.strftime("%Y-%m-%d %H:%M")}
    run_id = ask(agent, token, "POST", "testsets/" + testset_id + "/run", body)["runId"]
    waits = 0
    while waits < MOST_WAITS:
        time.sleep(WAIT_S)
        run = ask(agent, token, "GET", "testruns/" + run_id, None)
        if run.get("state") in FINISHED:
            return run
        waits = waits + 1
    raise RuntimeError("timeout: the built-in evaluation run had not finished after 30 minutes")


def questions_of(agent, run):
    """Each test case's question and expected answer, by test case id, from Dataverse (read only)."""
    table = agent["settings"]["builtin_eval"]
    url, token = dataverse.sign_in({"url": table["dataverse_url"], "tenant_id": table["tenant_id"]})
    questions = {}
    for case in run.get("testCasesResults", []):
        query = "botcomponents?$select=name,data&$filter=botcomponentid eq " + case["testCaseId"]
        for row in dataverse.read_rows(url, token, query):
            asked = {"question": line_value(row["data"], "input")}
            asked["expected"] = line_value(row["data"], "expectedOutput")
            # The row's name is the question too, cut at 500 characters.
            if asked["question"] == "":
                asked["question"] = row["name"]
            questions[case["testCaseId"]] = asked
    return questions


def line_value(data, key):
    """The value of a "key: value" line in a test case's data (its YAML), or "" if there is none."""
    for line in data.splitlines():
        line = line.strip()
        if line.startswith("- "):
            line = line[2:]
        if line.startswith(key + ": "):
            value = line.split(": ", 1)[1].strip()
            # YAML puts quotes around some values, like 'It''s 14 days.' (two quotes there stand for one).
            if value.startswith("'") and value.endswith("'"):
                value = value[1:-1].replace("''", "'")
            if value.startswith('"') and value.endswith('"'):
                value = value[1:-1]
            return value
    return ""


def run_rows(run, questions):
    """Each test case of a finished run as a row, in the shape builtin_import.read_export gives back."""
    rows = []
    for case in run.get("testCasesResults", []):
        asked = questions.get(case["testCaseId"], {"question": "(question not found)", "expected": ""})
        row = {"question": asked["question"], "expectedResponse": asked["expected"], "actualResponse": ""}
        row["methods"] = []
        for metric in case.get("metricsResults", []):
            result = metric.get("result") or {}
            row["methods"].append([metric["type"], result.get("status", ""), "", reason_of(result)])
        rows.append(row)
    return rows


def reason_of(result):
    """A method's reason: the judge's words, its error, and what it found (like "score 75")."""
    words = []
    if result.get("aiResultReason"):
        words.append(result["aiResultReason"])
    if result.get("errorReason"):
        words.append("error " + result["errorReason"])
    data = result.get("data") or {}
    for key in data:
        words.append(key + " " + str(data[key]))
    if len(words) == 0:
        return "the built-in evaluation gave no reason"
    return "; ".join(words)
