"""Custom checks: plain functions a project writes in agents/<agent>/checks.py and names in the custom column.

A custom check looks like this, and gives back (passed, reason):

    def check_score_shown(case, trace):
        for turn in trace["turns"]:
            for message in turn["messages"]:
                if "Score:" in message["text"]:
                    return True, "The score was shown in turn " + str(turn["index"]) + "."
        return False, "No message showed the score."
"""

import importlib.util
from pathlib import Path

from csevals.validate_cases import split_list


def load_custom_checks(agent_folder):
    """The agent's checks.py as a module, or None when the agent has no checks.py."""
    path = Path(agent_folder) / "checks.py"
    if not path.is_file():
        return None
    # This is how Python loads a .py file from a folder that is not a package.
    spec = importlib.util.spec_from_file_location("checks_of_" + Path(agent_folder).name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_custom(value, case, trace, module):
    """Run each check named in the custom column, like "custom:check_score_shown; custom:check_total"."""
    grades = []
    for item in split_list(value):
        name = item.replace("custom:", "", 1).strip()
        grade = {"check": "custom:" + name, "result": "invalid", "reason": ""}
        if module is None or not hasattr(module, name):
            grade["reason"] = "There is no function " + name + " in the agent's checks.py."
        else:
            # A mistake in a project's own check should not stop the other checks.
            try:
                passed, reason = getattr(module, name)(case, trace)
                grade["result"] = "fail"
                if passed:
                    grade["result"] = "pass"
                grade["reason"] = reason
            except Exception as error:
                grade["reason"] = "The check stopped with " + type(error).__name__ + ": " + str(error)
        grades.append(grade)
    return grades
