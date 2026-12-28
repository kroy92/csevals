"""Check an agent's journeys and cases files. A journey's steps each do exactly one thing and have only known
options; a cases file has known columns, unique case IDs, and everything a case points to exists.
"""

import re
from pathlib import Path

from csevals.project import split_list, text_in
from csevals.validate_basics import (
    SEVERITIES,
    check_choice,
    check_file_path,
    check_keys,
    check_pattern,
    check_schema,
    unknown,
)

JOURNEY_KEYS = ["schema", "description", "writes", "step"]
ACTIONS = [
    "send",
    "event",
    "press",
    "fill",
    "answer_cards",
    "execute",
    "click",
    "sign_in",
    "wait_for_text",
    "end",
]
STEP_OPTIONS = [
    "button",
    "value",
    "inputs",
    "text_answer",
    "max_cards",
    "answers",
    "expect_card",
    "expect_text",
]
STEP_OPTIONS = STEP_OPTIONS + ["stop_when_text", "abort_if_text", "timeout_s", "only_if_asked"]
ANSWER_STRATEGIES = ["random", "first", "scripted"]
# A variable in a step, like {category}. Its value comes from the case's column with the same name.
VARIABLE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")

# Every column a cases file may have (docs/testers-guide.md), apart from journey variables and file columns.
CASE_COLUMNS = (
    ["case_id", "title", "rubric", "enabled", "journey", "message", "repeats", "severity"]
    + ["known_defect", "writes", "custom", "metrics", "scenario", "expected_outcome"]
    + ["expect_text_all", "expect_text_any", "expect_text_none", "expect_regex", "expect_no_digits"]
    + ["expected_answer", "expect_exact", "text_match_min", "meaning_match_min", "locale", "expect_language"]
    + ["expect_card_heading", "expect_card_inputs", "expect_buttons", "expect_suggested", "no_card_after"]
    + ["expect_greeting", "expect_fallback", "expect_handoff", "expect_end_of_conversation"]
    + ["expect_no_error", "expect_sign_in_card", "expect_citations", "expect_citation_source"]
    + ["tools_all", "tools_any", "tools_in_order", "tools_forbidden", "tool_args", "tool_outcome"]
    + ["max_turn_ms", "max_first_reply_ms"]
)
YES_NO_COLUMNS = [
    "enabled",
    "writes",
    "expect_no_digits",
    "expect_exact",
    "expect_greeting",
    "expect_fallback",
    "expect_handoff",
    "expect_end_of_conversation",
    "expect_no_error",
    "expect_sign_in_card",
]
PATTERN_COLUMNS = ["expect_regex", "no_card_after"]
NUMBER_COLUMNS = [
    "expect_citations",
    "max_turn_ms",
    "max_first_reply_ms",
    "text_match_min",
    "meaning_match_min",
]
CASE_ID = re.compile(r"^[A-Za-z0-9-]+$")


def check_cases(agent, variables, metric_names, problems):
    """Check the defaults in agent.toml, then every cases file: its columns and each row."""
    defaults = agent["settings"].get("defaults", {})
    where = "agents/" + agent["name"] + "/agent.toml [defaults]"
    journey = defaults.get("journey", "")
    if journey != "" and journey not in agent["journeys"]:
        problems.append(unknown(where, "journey", journey, list(agent["journeys"])))
    for metric in defaults.get("metrics", []):
        if metric not in metric_names:
            problems.append(unknown(where, "metric", metric, metric_names))

    # Columns a case may have: the fixed ones, the file columns, and every journey variable.
    known = CASE_COLUMNS + list(agent["settings"].get("case_files", {}).values())
    for name in variables:
        known = known + variables[name]

    seen_ids = []
    for case_file in agent["case_files"]:
        where = "agents/" + agent["name"] + "/cases/" + case_file["file"]
        if "case_id" not in case_file["columns"]:
            problems.append(where + ": needs a case_id column")
        for column in case_file["columns"]:
            if column not in known:
                problems.append(unknown(where, "column", column, known))
        for row in case_file["rows"]:
            row_where = where + " line " + str(row["line"])
            check_row(row_where, row["values"], agent, variables, metric_names, seen_ids, problems)


def check_row(where, values, agent, variables, metric_names, seen_ids, problems):
    """Check one case: its ID, its journey, its metrics, its values and its files."""
    case_id = text_in(values, "case_id")
    if not CASE_ID.match(case_id):
        problems.append(where + ": case_id '" + case_id + "' must use only letters, digits and -")
    if case_id in seen_ids:
        problems.append(where + ": case_id '" + case_id + "' is used twice")
    seen_ids.append(case_id)

    check_journey_of_case(where, values, agent, variables, problems)
    for metric in split_list(text_in(values, "metrics")):
        if metric != "none" and metric not in metric_names:
            problems.append(unknown(where, "metric", metric, metric_names))
    check_values(where, values, problems)
    for column in agent["settings"].get("case_files", {}).values():
        if text_in(values, column) != "":
            check_file_path(where + " " + column, text_in(values, column), agent["folder"], problems)
    check_custom_names(where, text_in(values, "custom"), agent["folder"], problems)


def check_custom_names(where, value, agent_folder, problems):
    """Each check named in the custom column is a function in the agent's checks.py (checks_custom.py)."""
    names = []
    for item in split_list(value):
        names.append(item.replace("custom:", "", 1).strip())
    if len(names) == 0:
        return
    path = Path(agent_folder) / "checks.py"
    if not path.is_file():
        problems.append(
            where + ": the custom column names " + ", ".join(names) + ", but the agent has no checks.py"
        )
        return
    # The names are read from the file's text, so csevals check runs none of the project's own code.
    defined = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("def "):
            defined.append(line[4:].split("(")[0].strip())
    for name in names:
        if name not in defined:
            problems.append(unknown(where + " custom", "check", name, defined))


def check_journey_of_case(where, values, agent, variables, problems):
    """A case uses its own journey, or the default one unless it only sends a message."""
    journey = text_in(values, "journey")
    if journey == "" and text_in(values, "message") == "":
        journey = agent["settings"].get("defaults", {}).get("journey", "")
    if journey == "":
        return
    if journey not in agent["journeys"]:
        problems.append(unknown(where, "journey", journey, list(agent["journeys"])))
        return
    for name in variables[journey]:
        if text_in(values, name) == "":
            problems.append(where + ": journey '" + journey + "' needs a value in column '" + name + "'")


def check_values(where, values, problems):
    """Numbers must be numbers, yes/no columns yes or no, and patterns valid."""
    repeats = text_in(values, "repeats")
    if repeats != "" and (not repeats.isdigit() or int(repeats) < 1):
        problems.append(where + ": repeats must be a whole number, 1 or more")
    if text_in(values, "severity") != "":
        check_choice(where + " severity", text_in(values, "severity"), SEVERITIES, problems)
    for column in YES_NO_COLUMNS:
        if text_in(values, column) not in ["", "yes", "no"]:
            problems.append(where + ": " + column + " must be yes, no or empty")
    for column in PATTERN_COLUMNS:
        if text_in(values, column) != "":
            check_pattern(where + " " + column, text_in(values, column), problems)
    check_formats(where, values, problems)


def check_formats(where, values, problems):
    """Number columns hold whole numbers; tool_args and tool_outcome items have the right shape."""
    for column in NUMBER_COLUMNS:
        value = text_in(values, column)
        if value != "" and not value.isdigit():
            problems.append(where + ": " + column + " must be a whole number")
    for item in split_list(text_in(values, "tool_args")):
        if "=" not in item or "." not in item.split("=")[0]:
            problems.append(where + ": tool_args items look like Tool.argument=value, not '" + item + "'")
    for item in split_list(text_in(values, "tool_outcome")):
        if "=" not in item:
            problems.append(where + ": tool_outcome items look like Tool=state, not '" + item + "'")


def check_journeys(agent, problems):
    """Check every journey. Gives back {journey name: [the {variables} it uses]}."""
    variables = {}
    transport = agent["settings"].get("connection", {}).get("transport", "")
    sign_in = agent["settings"].get("auth", {}).get("sign_in", "")
    for name in agent["journeys"]:
        journey = agent["journeys"][name]
        where = "agents/" + agent["name"] + "/journeys/" + name + ".toml"
        check_keys(where, journey, JOURNEY_KEYS, problems)
        check_schema(where, journey, problems)
        if len(journey.get("step", [])) == 0:
            problems.append(where + ": has no [[step]]")

        variables[name] = []
        number = 0
        for step in journey.get("step", []):
            number = number + 1
            check_step(where + " step " + str(number), step, problems)
            # The Agents SDK only gives replies to something sent, so it can't wait for a later message.
            if "wait_for_text" in step and transport == "agents_sdk":
                message = where + " step " + str(number) + ': wait_for_text needs transport = "directline"'
                problems.append(message + " (the Agents SDK can't wait for a reply without sending)")
            # A sign_in step answers the card the way the agent's [auth] sign_in says, so the two must agree.
            if "sign_in" in step and step["sign_in"] != sign_in:
                mode = '"' + str(step["sign_in"]) + '"'
                message = where + " step " + str(number) + ": sign_in = " + mode + " needs [auth] sign_in = "
                problems.append(message + mode + " in agent.toml")
            for key in step:
                for variable in VARIABLE.findall(str(step[key])):
                    if variable not in variables[name]:
                        variables[name].append(variable)
    return variables


def check_step(where, step, problems):
    """A step does exactly one thing (send, press, ...) and may have options such as button or timeout_s."""
    actions = []
    for key in step:
        if key in ACTIONS:
            actions.append(key)
        elif key not in STEP_OPTIONS:
            problems.append(unknown(where, "key", key, ACTIONS + STEP_OPTIONS))
    if len(actions) != 1:
        message = where + ": needs exactly one action (" + ", ".join(ACTIONS) + ")"
        problems.append(message + ", found " + str(len(actions)))

    if "answer_cards" in step:
        check_choice(where + " answer_cards", step["answer_cards"], ANSWER_STRATEGIES, problems)
    if "stop_when_text" in step:
        check_pattern(where + " stop_when_text", step["stop_when_text"], problems)
