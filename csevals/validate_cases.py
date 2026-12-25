"""Check an agent's cases files: known columns, unique case IDs, and everything a case points to."""

import re

from csevals.validate_basics import SEVERITIES, check_choice, check_file_path, check_pattern, unknown

# Every column a cases file may have (PLAN.md section 5.4), apart from journey variables and file columns.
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


def text_in(values, column):
    """The text in one column of a case. A short row gives None for missing columns, so that becomes ""."""
    value = values.get(column)
    if value is None:
        return ""
    return value.strip()


def split_list(text):
    """Turn "a; b;c" into ["a", "b", "c"]. Empty text gives an empty list."""
    items = []
    for part in text.split(";"):
        if part.strip() != "":
            items.append(part.strip())
    return items


def listed(items):
    """The opposite of split_list: ["a", "b"] becomes "a; b". An empty list becomes "none"."""
    if len(items) == 0:
        return "none"
    return "; ".join(items)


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
