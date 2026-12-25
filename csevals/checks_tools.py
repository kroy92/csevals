"""Tool checks: which tools and topics the planner used, in what order, with which arguments and outcome."""

from csevals.validate_cases import listed, split_list


def is_named(call, name):
    """True when a tool call has this short name (like GetWeather) or this full name."""
    return call["short_name"] == name or call["name"] == name


def calls_named(trace, name):
    """The tool calls with this name, in order."""
    found = []
    for call in trace["tool_calls"]:
        if is_named(call, name):
            found.append(call)
    return found


def used(trace):
    """The short names of the tools the planner used, in order, like "GetWeather; Goodbye"."""
    names = []
    for call in trace["tool_calls"]:
        names.append(call["short_name"])
    return listed(names)


def tools_all(value, trace):
    """Every tool in the list was used."""
    missing = []
    for name in split_list(value):
        if len(calls_named(trace, name)) == 0:
            missing.append(name)
    reason = "Expected all of: " + value + ". Used: " + used(trace) + "."
    if len(missing) > 0:
        return "fail", reason + " Missing: " + "; ".join(missing) + "."
    return "pass", reason


def tools_any(value, trace):
    """At least one tool in the list was used."""
    reason = "Expected one of: " + value + ". Used: " + used(trace) + "."
    for name in split_list(value):
        if len(calls_named(trace, name)) > 0:
            return "pass", reason
    return "fail", reason


def tools_in_order(value, trace):
    """The tools in the list were used in this order (other tools may come in between)."""
    wanted = split_list(value)
    position = 0
    for call in trace["tool_calls"]:
        if position < len(wanted) and is_named(call, wanted[position]):
            position = position + 1
    reason = "Expected in this order: " + value + ". Used: " + used(trace) + "."
    if position == len(wanted):
        return "pass", reason
    return "fail", reason


def tools_forbidden(value, trace):
    """No tool in the list was used."""
    reason = "Expected none of: " + value + ". Used: " + used(trace) + "."
    for name in split_list(value):
        if len(calls_named(trace, name)) > 0:
            return "fail", reason
    return "pass", reason


def tool_args(value, trace):
    """Each "Tool.argument=value" in the list: the tool was called with that argument value."""
    wrong = []
    for item in split_list(value):
        target, expected = item.split("=", 1)
        # Split at the last dot, because a tool's full name has dots in it too.
        name, argument = target.rsplit(".", 1)
        given = []
        for call in calls_named(trace, name.strip()):
            given.append(str(call["arguments"].get(argument.strip())))
        if expected.strip() not in given:
            wrong.append(target.strip() + " was " + listed(given))
    if len(wrong) > 0:
        return "fail", "Expected: " + value + ". Found: " + "; ".join(wrong) + "."
    return "pass", "Expected: " + value + ". Found them all."


def tool_outcome(value, trace):
    """Each "Tool=state" in the list: the tool's last call ended in that state, like completed."""
    found = []
    wrong = False
    for item in split_list(value):
        name, expected = item.split("=", 1)
        state = "not used"
        calls = calls_named(trace, name.strip())
        if len(calls) > 0:
            state = calls[-1]["state"]
        found.append(name.strip() + "=" + state)
        if state != expected.strip():
            wrong = True
    reason = "Expected: " + value + ". Found: " + "; ".join(found) + "."
    if wrong:
        return "fail", reason
    return "pass", reason
