"""Check a loaded project (see project.py) before anything runs. Every problem is one line of plain text."""

from csevals import (
    project,
    validate_agent,
    validate_cases,
    validate_journeys,
    validate_rubrics,
    validate_side_effects,
)
from csevals.validate_basics import check_choice, check_env, check_keys, check_schema, table_at, unknown

PROJECT_KEYS = ["schema", "name", "agents", "judge", "judges", "limits", "privacy"]
JUDGE_KEYS = ["name", "max_tokens_per_run", "metric_timeout_s"]
JUDGE_SETTINGS = ["provider", "url", "deployment", "reasoning", "auth", "parallel_calls", "api_version"]
JUDGE_SETTINGS = JUDGE_SETTINGS + ["api_key", "tenant_id", "client_id", "service_connection_id"]
# Addresses, IDs and keys of a judge must come from environment variables.
JUDGE_ENV_SETTINGS = ["url", "api_key", "tenant_id", "client_id", "service_connection_id"]
LIMIT_KEYS = ["max_parallel_chats", "max_messages_per_minute", "max_write_cases_per_run"]
PRIVACY_KEYS = ["share_chat_text", "keep_private_days"]
PROVIDERS = ["foundry_gpt", "foundry_claude", "azure_openai"]
JUDGE_SIGN_IN = ["azure_cli", "azure_pipelines", "managed_identity", "api_key"]


def check_project_file(settings, problems):
    """Check project.toml: known settings, the judges, and that the chosen judge exists."""
    where = "project.toml"
    check_keys(where, settings, PROJECT_KEYS, problems)
    check_schema(where, settings, problems)

    judges = table_at(where, settings, "judges", problems)
    for name in judges:
        judge_where = where + " [judges." + name + "]"
        check_keys(judge_where, judges[name], JUDGE_SETTINGS, problems)
        check_choice(judge_where + " provider", judges[name].get("provider"), PROVIDERS, problems)
        check_choice(judge_where + " auth", judges[name].get("auth", "azure_cli"), JUDGE_SIGN_IN, problems)
        for key in judge_needs(judges[name]):
            if key not in judges[name]:
                problems.append(judge_where + ": needs " + key)
        check_env(judge_where, judges[name], JUDGE_ENV_SETTINGS, problems)

    judge = table_at(where, settings, "judge", problems)
    check_keys(where + " [judge]", judge, JUDGE_KEYS, problems)
    if "name" in judge and judge["name"] not in judges:
        problems.append(unknown(where + " [judge]", "judge", str(judge["name"]), list(judges)))

    limits = table_at(where, settings, "limits", problems)
    check_keys(where + " [limits]", limits, LIMIT_KEYS, problems)
    privacy = table_at(where, settings, "privacy", problems)
    check_keys(where + " [privacy]", privacy, PRIVACY_KEYS, problems)
    days = privacy.get("keep_private_days", 0)
    if not isinstance(days, int) or days < 0:
        problems.append(where + " [privacy] keep_private_days: needs a whole number of days, 0 or more")


def judge_needs(table):
    """The settings a judge must have, for its provider and its sign-in."""
    needed = ["url", "deployment"]
    if table.get("provider") == "azure_openai":
        needed.append("api_version")
    auth = table.get("auth", "azure_cli")
    if auth == "api_key":
        needed.append("api_key")
    if auth == "azure_pipelines":
        needed = needed + ["tenant_id", "client_id", "service_connection_id"]
    return needed


def how_many(number, word):
    """Write a count in words: how_many(1, "case") gives "1 case", how_many(3, "case") gives "3 cases"."""
    if number == 1:
        return "1 " + word
    return str(number) + " " + word + "s"


def load_and_check(folder):
    """Load a project and check its files. Gives back (the project, the problems, a one-line summary)."""
    try:
        loaded = project.load_project(folder)
    except ValueError as error:
        return None, [str(error)], ""
    problems, summary = check_project(loaded)
    if len(problems) > 0:
        return None, problems, ""
    return loaded, [], summary


def check_project(loaded):
    """Check every file of a loaded project. Gives back the list of problems and a one-line summary."""
    problems = []
    check_project_file(loaded["settings"], problems)

    cases = 0
    journeys = 0
    metrics = 0
    side_effects = 0
    for name in loaded["agents"]:
        agent = loaded["agents"][name]
        validate_agent.check_agent_file(agent, problems)
        metric_names = validate_rubrics.check_rubrics(agent, problems)
        variables = validate_journeys.check_journeys(agent, problems)
        validate_cases.check_cases(agent, variables, metric_names, problems)
        side_effects = side_effects + validate_side_effects.check_side_effects(agent, problems)

        journeys = journeys + len(agent["journeys"])
        metrics = metrics + len(metric_names)
        for case_file in agent["case_files"]:
            cases = cases + len(case_file["rows"])

    summary = how_many(len(loaded["agents"]), "agent") + ", " + how_many(cases, "case") + ", "
    summary = summary + how_many(journeys, "journey") + ", " + how_many(metrics, "metric") + ", "
    summary = summary + how_many(side_effects, "side-effect check")
    return problems, summary
