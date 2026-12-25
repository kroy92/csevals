"""Check the judge before a run, without loading DeepEval (judges.py does): its settings and their values,
then whether its service takes its sign-in. That is one request for the list of its models, which uses no
tokens: a sign-in from the wrong tenant gets a token from Entra ID but is refused here, before any chat."""

import requests
from azure.core.exceptions import ClientAuthenticationError

from csevals import credentials, settings
from csevals.transport_problems import problem_of_status
from csevals.validate import PROVIDERS
from csevals.validate_basics import check_choice, did_you_mean

# Who the sign-in tokens are for: Foundry (as in the proof of concept) and Azure OpenAI.
FOUNDRY_SCOPE = "https://ai.azure.com/.default"
AZURE_OPENAI_SCOPE = "https://cognitiveservices.azure.com/.default"


def judge_problems(project_settings):
    """Check the judge's settings before a run. Gives back a list of problems (empty: OK)."""
    judges = project_settings.get("judges", {})
    name = str(project_settings.get("judge", {}).get("name", ""))
    if name not in judges:
        return ["project.toml [judge]: unknown judge '" + name + "'" + did_you_mean(name, list(judges))]

    table = judges[name]
    where = "project.toml [judges." + name + "]"
    problems = []
    check_choice(where + " provider", table.get("provider"), PROVIDERS, problems)
    for key in needed_settings(table):
        if key not in table:
            problems.append(where + ": needs " + key)
        else:
            value_problem(where + " " + key, str(table[key]), problems)
    if table.get("auth") == "azure_pipelines":
        value_problem(where + " auth", "env:SYSTEM_ACCESSTOKEN", problems)
    if settings.upload_problem() != "":
        problems.append(settings.upload_problem())
    return problems


def needed_settings(table):
    """The settings this judge must have, for its provider and its sign-in."""
    needed = ["url", "deployment"]
    if table.get("provider") == "azure_openai":
        needed.append("api_version")
    auth = table.get("auth", "azure_cli")
    if auth == "api_key":
        needed.append("api_key")
    if auth == "azure_pipelines":
        needed = needed + ["tenant_id", "client_id", "service_connection_id"]
    return needed


def value_problem(where, text, problems):
    """Add a problem when an env: value is not set. The message names the variable, never a value."""
    try:
        settings.get_value(text)
    except ValueError as error:
        problems.append(where + ": " + str(error))


def service_problem(project_settings):
    """Sign in as the judge does and ask its service for its models (no tokens used). Gives back a problem
    that starts with its kind, like "sign-in: ...", or "" when the judge is ready."""
    table = project_settings["judges"][project_settings["judge"]["name"]]
    headers = {}
    if table.get("auth", "azure_cli") == "api_key":
        headers["api-key"] = settings.get_secret(table["api_key"])
    else:
        scope = FOUNDRY_SCOPE
        if table["provider"] == "azure_openai":
            scope = AZURE_OPENAI_SCOPE
        try:
            token = credentials.credential_for(table).get_token(scope)
        except ClientAuthenticationError as error:
            # azure-identity's first line says what went wrong, like an az login that has run out.
            return "sign-in: " + str(error).splitlines()[0]
        headers["Authorization"] = "Bearer " + token.token

    url = settings.get_value(table["url"]).rstrip("/") + "/openai/v1/models"
    try:
        response = requests.get(url, headers=headers, timeout=30)
    except requests.RequestException:
        return "connection: could not reach the judge's address (project.toml [judges] url)"
    if response.status_code == 200:
        return ""
    # A sign-in the service won't take, like a token from another tenant than the judge's, gets 400.
    status = str(response.status_code)
    if response.status_code in [400, 401, 403]:
        return "sign-in: the judge's service refused the sign-in (" + status + "): " + response.text[:200]
    kind, words = problem_of_status(response.status_code)
    return kind + ": " + words + ": " + response.text[:200]
