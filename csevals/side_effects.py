"""Side effects: what a chat saved in Dataverse, checked with the read-only queries in side_effects.toml.

Each query keeps to one case's rows: the test learner's ({learner_filter}) in the case's own time window
({case_started} to {case_finished}), or a row an earlier check found that way, like
{attempt.contoso_assessmenttakenid}. csevals check makes sure of that. The transcript check reads the
conversationtranscript rows of one chat, found by its conversation id.
"""

import json
import time

import requests
from azure.core.exceptions import ClientAuthenticationError

from csevals import dataverse, settings
from csevals.side_effect_rules import grade_rows
from csevals.validate_side_effects import PLACEHOLDER

# How long a check with wait_s waits between two reads of its rows.
WAIT_STEP_S = 10
NO_TRANSCRIPT = (
    "Found no transcript. Copilot Studio writes it about 30 minutes after a chat goes quiet, "
    "and never in developer environments."
)


def case_grades(agent, chat):
    """The side-effect grades of one live chat: none when the agent has no side_effects.toml or the chat's
    journey is not one of its journeys. When Dataverse can't be read, one invalid grade says why."""
    table = agent["side_effects"]
    if table is None or chat["journey_name"] not in table.get("journeys", []):
        return []
    try:
        url, token = dataverse.sign_in(table)
        values = learner_values(table, url, token, settings.get_value(agent["settings"]["auth"]["user"]))
        # A save that ends just after the chat, and Dataverse's own clock, get a minute's room.
        return check_case(table, url, token, values, chat["started"], chat["finished"] + 60)
    except (ValueError, ClientAuthenticationError, requests.RequestException) as error:
        # The setup or the connection needs fixing; the chat itself may be fine, so this is not a failure.
        reason = "Could not read Dataverse, so nothing was checked: " + str(error).splitlines()[0]
        return [{"check": "side effects", "result": "invalid", "reason": reason}]


def fill(text, values):
    """Put the values into a query, so "{case_started}" becomes "2026-12-23T10:15:00Z"."""
    for name in PLACEHOLDER.findall(text):
        text = text.replace("{" + name + "}", str(values[name]))
    return text


def time_text(seconds):
    """A time as Dataverse filters take it, in UTC, like 2026-12-23T10:15:00Z."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(seconds))


def learner_values(table, url, token, test_user):
    """Find the test learner in Dataverse (once per run). Gives back the values every query can use."""
    learner = table["learner"]
    values = {"test_user": test_user}
    rows = dataverse.read_rows(url, token, fill(learner["lookup"], values))
    if len(rows) != 1:
        # The run's setup needs fixing (the test user is missing or found twice); it is not the agent's fault.
        found = "Found " + str(len(rows)) + " rows in " + learner["lookup"].split("?")[0] + "."
        raise ValueError("Expected the test user once in Dataverse. " + found)
    values["learner_id"] = rows[0][learner["id_column"]]
    values["learner_filter"] = fill(learner["filter"], values)
    return values


def check_case(table, url, token, values, started, finished):
    """Run every [[check]] for one case's chat (started and finished in seconds). Gives back its grades."""
    values = dict(values)
    values["case_started"] = time_text(started)
    values["case_finished"] = time_text(finished)
    grades = []
    for check in table["check"]:
        name = "side effect: " + check["name"]
        missing = missing_value(check["query"], values)
        if missing != "":
            reason = "Expected {" + missing + "} from an earlier check. Found none (that check found no row)"
            reason = reason + ", so this could not be checked."
            grades.append({"check": name, "result": "invalid", "reason": reason})
            continue
        rows, result, reason = read_and_grade(check, url, token, fill(check["query"], values))
        grades.append({"check": name, "result": result, "reason": reason})
        # The next checks can use the first row's columns, like {attempt.contoso_assessmenttakenid}.
        if "save_as" in check and len(rows) > 0:
            for column in rows[0]:
                values[check["save_as"] + "." + column] = rows[0][column]
    return grades


def read_and_grade(check, url, token, query):
    """Read a check's rows and grade them. With wait_s, read them again every 10 seconds until the rule
    holds or the time is up: for what the agent does after the chat, like a trigger setting a priority."""
    rows = dataverse.read_rows(url, token, query)
    result, reason = grade_rows(check, rows)
    waited = 0
    while result != "pass" and waited < check.get("wait_s", 0):
        time.sleep(WAIT_STEP_S)
        waited = waited + WAIT_STEP_S
        rows = dataverse.read_rows(url, token, query)
        result, reason = grade_rows(check, rows)
    if waited > 0:
        reason = reason + " (read again for " + str(waited) + " s)"
    return rows, result, reason


def missing_value(query, values):
    """The first {placeholder} in a query that has no value yet, or "" if every one has a value."""
    for name in PLACEHOLDER.findall(query):
        if name not in values:
            return name
    return ""


def read_transcript(url, token, conversation_id):
    """Every activity Copilot Studio recorded for one chat, from its conversationtranscript rows."""
    # A row's name is the conversation id, "_" and the agent's id. A long chat is split over several rows.
    query = "conversationtranscripts?$select=content&$filter=startswith(name,'" + conversation_id + "_')"
    activities = []
    for row in dataverse.read_rows(url, token, query):
        for activity in json.loads(row["content"])["activities"]:
            activities.append(activity)
    return activities


def check_transcript(activities, kinds):
    """The ready-made transcript check: did Copilot Studio record these kinds of activity (valueType)?"""
    if len(activities) == 0:
        return "invalid", NO_TRANSCRIPT
    found = []
    for activity in activities:
        kind = activity.get("valueType", "")
        if kind != "" and kind not in found:
            found.append(kind)
    reason = "Expected " + ", ".join(kinds) + ". Found " + ", ".join(found) + "."
    for kind in kinds:
        if kind not in found:
            return "fail", reason
    return "pass", reason
