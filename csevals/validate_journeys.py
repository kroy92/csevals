"""Check an agent's journeys: each step does exactly one thing and has only known options."""

import re

from csevals.validate_basics import check_choice, check_keys, check_pattern, check_schema, unknown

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
    "stop_when_text",
    "abort_if_text",
    "timeout_s",
    "only_if_asked",
]
ANSWER_STRATEGIES = ["random", "first", "scripted"]

# A variable in a step, like {category}. Its value comes from the case's column with the same name.
VARIABLE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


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
