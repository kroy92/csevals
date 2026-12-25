"""Which cases a run plays: every enabled case, or the ones chosen with --agent, --case or --rubric."""

from csevals.results import case_name
from csevals.validate_cases import text_in


def selected_cases(project, agents, case_ids, rubric):
    """One item per chosen case and repeat: its agent, its values, the repeat and a name like quiz-S1-r2."""
    items = []
    for name in project["agents"]:
        if len(agents) > 0 and name not in agents:
            continue
        agent = project["agents"][name]
        for case_file in agent["case_files"]:
            for row in case_file["rows"]:
                if is_chosen(row["values"], case_ids, rubric):
                    add_repeats(items, agent, row["values"])
    return items


def chosen_agents_only(project, chosen):
    """The project with only the agents of the chosen cases, so a live run's preflight checks what the run
    uses: an agent that isn't set up yet can't stop a run of the others."""
    narrowed = dict(project)
    narrowed["agents"] = {}
    for item in chosen:
        narrowed["agents"][item["agent"]] = project["agents"][item["agent"]]
    return narrowed


def is_chosen(case, case_ids, rubric):
    """A case is chosen when it is enabled and matches --case and --rubric (when they are given)."""
    if text_in(case, "enabled") == "no":
        return False
    if len(case_ids) > 0 and text_in(case, "case_id") not in case_ids:
        return False
    if rubric != "" and text_in(case, "rubric") != rubric:
        return False
    return True


def add_repeats(items, agent, case):
    """Add one item for each repeat of a case: its repeats column, else the agent's default, else 1."""
    repeats = text_in(case, "repeats")
    if repeats == "":
        repeats = str(agent["settings"].get("defaults", {}).get("repeats", 1))
    for repeat in range(1, int(repeats) + 1):
        name = case_name(agent["name"], text_in(case, "case_id"), repeat)
        items.append({"agent": agent["name"], "case": case, "repeat": repeat, "name": name})
