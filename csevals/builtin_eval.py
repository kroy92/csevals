"""csevals builtin-eval: run an agent's test set in Copilot Studio's own evaluation (the Evaluate tab) through
the Power Platform API, and make a csevals run of its results; or write the CSV a test set is made from.

Microsoft documents the API in "Automate agent evaluations with Power Platform API". csevals finds the agent's
test set by its name, starts a run, reads the run every 20 seconds until it has finished, and reads its
results. The results give each test case's id and each method's result, but not the question: that is in the
test case's own row in Dataverse (botcomponents), which csevals only reads. Each test case becomes a row like
the ones builtin.read_export reads from the Evaluate tab's export, so the run joins the report and the trend
the same way. The settings are in agent.toml [builtin_eval] (PLAN.md D9).
"""

import csv
import io
import os
import time
from pathlib import Path

import requests
from azure.core.exceptions import ClientAuthenticationError

from csevals import (
    auth_user,
    builtin,
    cli_report,
    dataverse,
    exit_codes,
    masking,
    settings,
    validate,
    variables,
)
from csevals.transport_problems import problem_of_status
from csevals.validate_cases import text_in

API = "https://api.powerplatform.com/copilotstudio/environments/"
API_VERSION = "?api-version=2024-10-01"
SCOPE = "https://api.powerplatform.com/.default"
FINISHED = ["Completed", "Failed", "Abandoned", "Cancelled", "Deleted"]
WAIT_S = 20
MOST_WAITS = 90  # 30 minutes
USAGE = (
    "Usage: csevals builtin-eval <project folder> --agent A --export <file.csv>\n"
    '   or: csevals builtin-eval <project folder> --agent A --testset "name" --live [--published]'
)


def builtin_eval_command(words):
    """csevals builtin-eval. Exit code 0 when it worked, 2 for a mistake in what was asked, 3 or 4 else."""
    options, problem = read_options(words)
    if problem != "":
        masking.say(problem)
        print(USAGE)
        return exit_codes.CONFIG
    loaded, problems, summary = validate.load_and_check(options["folder"])
    for problem in problems:
        masking.say(problem)
    if loaded is None:
        return exit_codes.CONFIG
    if options["agent"] not in loaded["agents"]:
        masking.say("No agent " + options["agent"] + " in this project.")
        return exit_codes.CONFIG
    agent = loaded["agents"][options["agent"]]
    if options["export"] != "":
        Path(options["export"]).write_text(testset_text(agent), encoding="utf-8")
        where = "In Copilot Studio: the agent's Evaluation tab > New evaluation > upload it."
        masking.say("Wrote " + options["export"] + ". " + where)
        return exit_codes.PASSED
    return run_builtin(loaded, agent, options)


def read_options(words):
    """The folder and options of csevals builtin-eval. Gives back (the options, a problem or "")."""
    options = {"folder": "", "agent": "", "export": "", "testset": "", "live": False, "published": False}
    index = 0
    while index < len(words):
        word = words[index]
        # The option's name without its two dashes, like "agent" for --agent, is its key in options.
        if word in ["--agent", "--export", "--testset"]:
            if index + 1 == len(words):
                return options, word + " needs a value"
            options[word[2:]] = words[index + 1]
            index = index + 1
        elif word == "--live" or word == "--published":
            options[word[2:]] = True
        elif word.startswith("-"):
            return options, "Unknown option: " + word
        else:
            options["folder"] = word
        index = index + 1
    if options["folder"] == "" or options["agent"] == "":
        return options, "Give the project folder and --agent."
    if options["export"] == "" and options["testset"] == "":
        return options, "Give --export <file.csv>, or --testset with the test set's name."
    return options, ""


def testset_text(agent):
    """The CSV a test set is made from: the question and expected answer of each one-message case."""
    # The import takes only these two columns; the test methods are chosen in Copilot Studio.
    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_ALL, lineterminator="\n")
    writer.writerow(["question", "expectedResponse"])
    for case_file in agent["case_files"]:
        for row in case_file["rows"]:
            case = row["values"]
            one_message = text_in(case, "message") != "" and text_in(case, "journey") == ""
            if one_message and text_in(case, "enabled") != "no":
                writer.writerow([text_in(case, "message"), text_in(case, "expected_answer")])
    return output.getvalue()


def run_builtin(loaded, agent, options):
    """Run the test set in the built-in evaluation, then make a csevals run of its results."""
    # Like csevals run --live, this uses the real agent (and Copilot Studio's judges).
    if not options["live"] or os.environ.get("CSEVALS_LIVE") != "1":
        masking.say("csevals builtin-eval runs the real agent, so it needs --live and CSEVALS_LIVE=1.")
        return exit_codes.CONFIG
    if "builtin_eval" not in agent["settings"]:
        masking.say("agents/" + agent["name"] + "/agent.toml has no [builtin_eval] table.")
        return exit_codes.CONFIG
    settings.load_env_file(loaded["folder"])
    for name in variables.env_names(agent["settings"]["builtin_eval"]):
        if not os.environ.get(name):
            masking.say("The environment variable " + name + " is not set.")
            return exit_codes.SIGN_IN
    try:
        token = auth_user.get_token(maker_of(agent), loaded["folder"], SCOPE, True)
        testset_id = find_testset(agent, token, options["testset"])
        masking.say("Running test set '" + options["testset"] + "' in Copilot Studio's evaluation...")
        run = run_testset(agent, token, testset_id, options["published"])
        rows = run_rows(run, questions_of(agent, run))
    except ValueError as error:
        masking.say(str(error))
        return exit_codes.CONFIG
    except ClientAuthenticationError as error:
        masking.say("Dataverse: sign-in: " + str(error).splitlines()[0])
        return exit_codes.SIGN_IN
    except RuntimeError as error:
        masking.say(str(error))
        return exit_codes.problem_code(str(error))
    mode = "built-in evaluation run (" + str(run.get("state")) + ")"
    made, summary = builtin.make_run(loaded, rows, mode)
    cli_report.print_summary(made, summary)
    return exit_codes.PASSED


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
    """Each test case of a finished run as a row, in the shape builtin.read_export gives back."""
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
