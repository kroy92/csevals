"""The rules a side-effect check gives for the rows its query found: rows, not_null and balanced.

balanced is the proof of concept's "answer keys are shuffled" rule, for any column: each allowed value about
equally often, and never more than max_run times in a row. Values not in the list (like "NA") are skipped.
"""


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
