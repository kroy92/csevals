"""Read settings, list the environment variables a project uses, and keep DeepEval quiet.

In a project's files, a value written as "env:NAME" comes from the environment variable NAME.
On a laptop those variables come from the project's .env file; in a pipeline they come from its variables.
A project uses the variables its files name as env:NAME, and the ones a sign-in reads by itself. csevals
doctor shows them, and the preflight stops a live run when one is not set.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

from csevals import masking

# Environment variables a sign-in reads by itself, although no file names them.
READ_BY_ITSELF = {
    "app_azure_pipelines": ["SYSTEM_ACCESSTOKEN"],
    "azure_pipelines": ["SYSTEM_ACCESSTOKEN"],
    "app_workload_identity": ["AZURE_FEDERATED_TOKEN_FILE"],
}
# DeepEval reads these when it is first imported, so quiet_deepeval() must run before that.
QUIET_DEEPEVAL = {
    "DEEPEVAL_TELEMETRY_OPT_OUT": "YES",  # don't send usage data to DeepEval
    "CONFIDENT_TRACING_ENABLED": "NO",  # don't send traces to Confident AI
    "DEEPEVAL_NO_INSPECT_PROMPT": "1",  # don't ask "open deepeval inspect?" after a run
    "DEEPEVAL_DISABLE_DOTENV": "1",  # DeepEval must not read .env files by itself
    # DeepEval would save each chat it scores in its own files, unmasked. csevals saves a masked copy itself.
    "DEEPEVAL_FILE_SYSTEM": "READ_ONLY",
}


def load_env_file(folder):
    """Read the .env file in folder, if there is one. Variables that are already set keep their value."""
    env_file = Path(folder) / ".env"
    if not env_file.is_file():
        return False
    load_dotenv(env_file, override=False)
    return True


def get_value(text):
    """Turn "env:NAME" into the value of environment variable NAME. Any other text is returned as it is."""
    if not text.startswith("env:"):
        return text

    # The error messages name the variable, never a value.
    name = text[4:]
    value = os.environ.get(name)
    if value is None:
        raise ValueError(
            "The environment variable " + name + " is not set. Add it to the project's .env file "
            "or to the pipeline's variables."
        )
    if value.strip() == "":
        raise ValueError("The environment variable " + name + " is empty.")
    return value


def get_secret(text):
    """Like get_value, but the value is also hidden from everything printed or saved from now on."""
    value = get_value(text)
    masking.hide(value, "<secret>")
    return value


def quiet_deepeval(private_folder):
    """Switch off DeepEval's telemetry, tracing, .env reading and saved files, and give it its own folder."""
    for name in QUIET_DEEPEVAL:
        os.environ[name] = QUIET_DEEPEVAL[name]
    # A results folder set outside csevals would still get DeepEval's unmasked copy of every run.
    os.environ.pop("DEEPEVAL_RESULTS_FOLDER", None)
    # DeepEval reads its saved settings, like a Confident AI key, from its folder (.deepeval\ in the current
    # folder). The run's private folder has none.
    os.environ["DEEPEVAL_CACHE_FOLDER"] = str(Path(private_folder) / "deepeval")


def upload_problem():
    """Return a message if DeepEval would upload results to Confident AI, otherwise an empty text."""
    if os.environ.get("CONFIDENT_API_KEY"):
        return (
            "CONFIDENT_API_KEY is set, so DeepEval would upload results to Confident AI. "
            "Remove it before running csevals."
        )
    return ""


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
