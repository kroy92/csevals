"""Check an agent's side_effects.toml: read-only Dataverse checks, each kept to one case's own rows."""

import re

from csevals.validate_basics import check_choice, check_env, check_keys, check_schema, table_at, unknown

SIDE_EFFECT_KEYS = ["schema", "url", "auth", "tenant_id", "client_id", "service_connection_id"]
SIDE_EFFECT_KEYS = SIDE_EFFECT_KEYS + ["learner", "journeys", "check"]
LEARNER_KEYS = ["lookup", "id_column", "filter"]
CHECK_KEYS = ["name", "query", "rows", "not_null", "balanced", "save_as", "wait_s"]
BALANCED_KEYS = ["column", "values", "max_run"]
SIGN_IN = ["azure_cli", "managed_identity", "azure_pipelines"]
# The values a query can use. A row saved by an earlier check (save_as) adds {<save_as>.<column>}.
VALUES = ["test_user", "learner_id", "learner_filter", "case_started", "case_finished"]

# A placeholder in a query, like {case_started} or {attempt.contoso_assessmenttakenid}.
PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_.]*)\}")


def check_side_effects(agent, problems):
    """Check side_effects.toml, if the agent has one. Gives back how many checks it has."""
    table = agent["side_effects"]
    if table is None:
        return 0
    where = "agents/" + agent["name"] + "/side_effects.toml"
    check_keys(where, table, SIDE_EFFECT_KEYS, problems)
    check_schema(where, table, problems)
    if "url" not in table:
        problems.append(where + ': needs url, like url = "env:DATAVERSE_URL"')
    check_env(where, table, ["url", "tenant_id", "client_id", "service_connection_id"], problems)
    check_choice(where + " auth", table.get("auth", "azure_cli"), SIGN_IN, problems)
    check_learner(where + " [learner]", table_at(where, table, "learner", problems), problems)
    check_journeys(where, table.get("journeys"), agent, problems)

    checks = table.get("check", [])
    if len(checks) == 0:
        problems.append(where + ": has no [[check]]")
    saved = []
    for number in range(len(checks)):
        check_one(where + " check " + str(number + 1), checks[number], saved, problems)
    return len(checks)


def check_learner(where, learner, problems):
    """[learner]: how to find the test learner, and the filter that keeps a query to the learner's rows."""
    check_keys(where, learner, LEARNER_KEYS, problems)
    for key in LEARNER_KEYS:
        if key not in learner:
            problems.append(where + ": needs " + key)
    if "{test_user}" not in str(learner.get("lookup", "{test_user}")):
        problems.append(where + " lookup: must use {test_user}, the user in agent.toml [auth]")
    if "{learner_id}" not in str(learner.get("filter", "{learner_id}")):
        problems.append(where + " filter: must use {learner_id}, the id the lookup found")


def check_journeys(where, journeys, agent, problems):
    """journeys: the journeys whose chats save something, so only their cases are checked."""
    if not isinstance(journeys, list):
        problems.append(where + ': needs journeys, a list like journeys = ["take_quiz"]')
        return
    for name in journeys:
        if name not in agent["journeys"]:
            problems.append(unknown(where + " journeys", "journey", str(name), list(agent["journeys"])))


def check_one(where, check, saved, problems):
    """One [[check]]: a name, a query that keeps to one case's rows, and at least one rule."""
    check_keys(where, check, CHECK_KEYS, problems)
    for key in ["name", "query"]:
        if key not in check:
            problems.append(where + ": needs " + key)
    check_query(where, str(check.get("query", "")), saved, problems)
    check_rules(where, check, problems)
    if "wait_s" in check and (not isinstance(check["wait_s"], int) or check["wait_s"] < 1):
        problems.append(where + ": wait_s must be a whole number of seconds, like wait_s = 120")
    if "save_as" in check:
        saved.append(str(check["save_as"]))


def check_query(where, query, saved, problems):
    """A query may use only known {values}, and must keep to one case's rows."""
    # One case's rows: the learner's rows in the case's time window, or a row an earlier check found that way.
    # Otherwise the query could read another learner's or another case's data.
    names = PLACEHOLDER.findall(query)
    keeps_to_case = "learner_filter" in names and "case_started" in names and "case_finished" in names
    for name in names:
        if name.split(".")[0] in saved:
            keeps_to_case = True
        elif name not in VALUES:
            problems.append(unknown(where + " query", "value", name, VALUES + saved))
    if not keeps_to_case:
        message = where + ": the query must keep to one case's rows: use {learner_filter}, {case_started} and"
        problems.append(message + " {case_finished}, or a value of a row an earlier check saved")


def check_rules(where, check, problems):
    """A check needs at least one rule (rows, not_null, balanced), each written the right way."""
    if "rows" not in check and "not_null" not in check and "balanced" not in check:
        problems.append(where + ": needs a rule: rows, not_null or balanced")
    if "rows" in check and (not isinstance(check["rows"], int) or check["rows"] < 0):
        problems.append(where + ": rows must be a whole number, like rows = 1")
    if "not_null" in check and not isinstance(check["not_null"], list):
        problems.append(where + ': not_null must be a list, like not_null = ["contoso_score"]')
    if "balanced" in check:
        check_balanced(where + " balanced", check["balanced"], problems)


def check_balanced(where, rule, problems):
    """balanced = { column = "answer", values = ["A", "B", "C", "D"], max_run = 2 }."""
    if not isinstance(rule, dict):
        problems.append(where + ': must be a table, like { column = "answer", values = ["A", "B"] }')
        return
    check_keys(where, rule, BALANCED_KEYS, problems)
    if "column" not in rule:
        problems.append(where + ": needs column")
    if not isinstance(rule.get("values"), list) or len(rule["values"]) == 0:
        problems.append(where + ': needs values, a list like values = ["A", "B", "C", "D"]')
    if not isinstance(rule.get("max_run"), int) or rule["max_run"] < 1:
        problems.append(where + ": needs max_run, a whole number from 1, like max_run = 2")
