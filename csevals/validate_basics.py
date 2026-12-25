"""Small checks used by the other validate files. Each one adds plain-text problems to a list."""

import difflib
import re

SEVERITIES = ["critical", "major", "minor"]


def did_you_mean(word, known_words):
    """Suggest the closest known word, like " (did you mean 'tools_all'?)", or "" if none is close."""
    close = difflib.get_close_matches(word, known_words, n=1)
    if len(close) == 0:
        return ""
    return " (did you mean '" + close[0] + "'?)"


def unknown(where, what, word, known_words):
    """A problem line for a name csevals doesn't know, with a suggestion if a known name is close."""
    return where + ": unknown " + what + " '" + word + "'" + did_you_mean(word, known_words)


def check_keys(where, table, known_keys, problems):
    """Add a problem for each key in table that csevals does not know."""
    for key in table:
        if key not in known_keys:
            problems.append(unknown(where, "setting", key, known_keys))


def check_choice(where, value, choices, problems):
    """Add a problem if value is missing or not one of the allowed choices."""
    allowed = ", ".join(choices)
    if value is None:
        problems.append(where + ": missing; it must be one of: " + allowed)
    elif value not in choices:
        message = where + ": '" + str(value) + "' must be one of: " + allowed
        problems.append(message + did_you_mean(str(value), choices))


def check_env(where, table, keys, problems):
    """IDs and secrets must be written as env:NAME. The value itself is never shown in the problem."""
    for key in keys:
        if key in table and not str(table[key]).startswith("env:"):
            message = where + ": '" + key + "' must be written as env:NAME"
            problems.append(message + " (IDs and secrets stay out of files)")


def check_schema(where, data, problems):
    """Every csevals file starts with schema = 1, so later versions can tell old files apart."""
    if data.get("schema") != 1:
        problems.append(where + ": needs schema = 1")


def check_pattern(where, text, problems):
    """Patterns (regular expressions) must be valid, or they would fail in the middle of a run."""
    try:
        re.compile(text)
    except re.error as error:
        problems.append(where + ": not a valid pattern: " + str(error))


def check_file_path(where, text, agent_folder, problems):
    """A file named in a case: a relative path with forward slashes, inside the agent folder, that exists."""
    if "\\" in text:
        problems.append(where + ": use forward slashes: " + text.replace("\\", "/"))
    elif text.startswith("/") or ":" in text or ".." in text.split("/"):
        problems.append(where + ": must be a path inside the agent folder, like data/notes.txt")
    elif not (agent_folder / text).is_file():
        problems.append(where + ": file not found: " + text)


def table_at(where, data, key, problems):
    """Return data[key] if it is a table. A missing one gives an empty table; anything else is a problem."""
    value = data.get(key, {})
    if not isinstance(value, dict):
        problems.append(where + ": '" + key + "' must be a table, like [" + key + "]")
        return {}
    return value
