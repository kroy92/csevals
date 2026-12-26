"""Side effects: what a chat saved in Dataverse, checked with the read-only queries in side_effects.toml.

Each query keeps to one case's rows: the test learner's ({learner_filter}) in the case's own time window
({case_started} to {case_finished}), or a row an earlier check found that way, like
{attempt.contoso_assessmenttakenid}. csevals check makes sure of that.

The rules a check gives for the rows its query found: rows, not_null and balanced. balanced is the proof of
concept's "answer keys are shuffled" rule, for any column: each allowed value about equally often, and never
more than max_run times in a row. Values not in the list (like "NA") are skipped.
"""

import time

import requests
from azure.core.exceptions import ClientAuthenticationError

from csevals import dataverse, settings
from csevals.validate_side_effects import PLACEHOLDER

# How long a check with wait_s waits between two reads of its rows.
WAIT_STEP_S = 10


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


def grade_rows(check, rows):
    """Check the rows a query found against the check's rules. Gives back (result, reason)."""
    problems = []
    if "rows" in check and len(rows) != check["rows"]:
        problems.append("Expected " + rows_text(check["rows"]) + ". Found " + rows_text(len(rows)) + ".")
    for column in check.get("not_null", []):
        for number in range(len(rows)):
            if rows[number].get(column) is None:
                found = "Found it empty in row " + str(number + 1) + "."
                problems.append("Expected " + column + " in every row. " + found)
    if "balanced" in check:
        rule = check["balanced"]
        problem = balance_problem(rule, rows)
        if problem != "":
            expected = "Expected " + rule["column"] + " spread evenly over " + ", ".join(rule["values"])
            problems.append(expected + ", at most " + str(rule["max_run"]) + " the same in a row. " + problem)
    if len(problems) > 0:
        return "fail", " ".join(problems)
    return "pass", "Found " + rows_text(len(rows)) + ", as expected."


def rows_text(count):
    """A number of rows in words: "1 row", "3 rows"."""
    if count == 1:
        return "1 row"
    return str(count) + " rows"


def values_in(rule, rows):
    """The column's allowed values, row by row (rows with other values, like "NA", are skipped)."""
    found = []
    for row in rows:
        value = row.get(rule["column"])
        if value in rule["values"]:
            found.append(value)
    return found


def balance_problem(rule, rows):
    """What was found when the values are not spread evenly (like "Found A A A B: ..."), or ""."""
    key = values_in(rule, rows)
    if len(key) == 0:
        return "Found none of them."

    # Each value about equally often. Example: 10 answers over 4 letters gives each letter 2 or 3 times.
    fewest = len(key) // len(rule["values"])
    most = fewest
    if len(key) % len(rule["values"]) != 0:
        most = fewest + 1
    problems = []
    for value in rule["values"]:
        count = key.count(value)
        if count < fewest or count > most:
            problems.append(value + " " + str(count) + " (expected " + str(fewest) + " to " + str(most) + ")")

    # Never the same value more than max_run times in a row.
    run = longest_run(key)
    if run > rule["max_run"]:
        problems.append(str(run) + " the same in a row")
    if len(problems) == 0:
        return ""
    return "Found " + " ".join(key) + ": " + ", ".join(problems) + "."


def longest_run(key):
    """The most times the same value comes in a row."""
    longest = 0
    run = 0
    previous = None
    for value in key:
        if value == previous:
            run = run + 1
        else:
            run = 1
        previous = value
        if run > longest:
            longest = run
    return longest
