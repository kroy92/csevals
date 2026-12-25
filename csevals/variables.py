"""The environment variables a project uses: the ones its files name as env:NAME, and the ones a sign-in reads
by itself. csevals doctor shows them, and the preflight stops a live run when one is not set."""

import os

# Environment variables a sign-in reads by itself, although no file names them.
READ_BY_ITSELF = {
    "app_azure_pipelines": ["SYSTEM_ACCESSTOKEN"],
    "azure_pipelines": ["SYSTEM_ACCESSTOKEN"],
    "app_workload_identity": ["AZURE_FEDERATED_TOKEN_FILE"],
}


def env_names(table):
    """The environment variables a table names with env:NAME, in its order."""
    names = []
    for key in table:
        value = table[key]
        if isinstance(value, str) and value.startswith("env:"):
            names.append(value[4:])
    return names


def agent_variables(agent):
    """An agent's variables: its [connection] and [auth] ones, and those its sign-in reads by itself."""
    connection = agent["settings"].get("connection", {})
    auth = agent["settings"].get("auth", {})
    return env_names(connection) + env_names(auth) + READ_BY_ITSELF.get(auth.get("method", ""), [])


def sign_in_variables(table):
    """The variables of a judge's or side effects' table, and those its sign-in reads by itself."""
    return env_names(table) + READ_BY_ITSELF.get(table.get("auth", "azure_cli"), [])


def not_set(loaded):
    """Every variable the project uses that is not set, each once, in the order they are named."""
    names = []
    for name in loaded["agents"]:
        agent = loaded["agents"][name]
        names = names + agent_variables(agent)
        if agent["side_effects"] is not None:
            names = names + sign_in_variables(agent["side_effects"])
    judge_name = loaded["settings"].get("judge", {}).get("name")
    if judge_name is not None:
        names = names + sign_in_variables(loaded["settings"]["judges"][judge_name])
    missing = []
    for name in names:
        if not os.environ.get(name) and name not in missing:
            missing.append(name)
    return missing
