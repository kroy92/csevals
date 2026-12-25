"""csevals doctor: what csevals would use for a project, without calling anything and without printing a
single value. It shows the versions, each agent's transport and sign-in (and the credential that means), the
judge's sign-in, and whether every environment variable the project names is set.
"""

import os
import platform
from importlib.metadata import version

import csevals
from csevals import exit_codes, masking, settings, validate, variables

PACKAGES = ["deepeval", "microsoft-agents-copilotstudio-client", "msal", "azure-identity"]
# What each sign-in method signs in with: an agent's [auth] method, or a judge's or side effect's auth.
SIGN_INS = {
    "user_device_code": "MSAL: a device code once, then the saved sign-in (csevals signin)",
    "user_browser": "MSAL: a browser window once, then the saved sign-in (csevals signin)",
    "user_cached": "MSAL: only the sign-in that csevals signin saved on this computer",
    "app_secret": "azure-identity ClientSecretCredential",
    "app_certificate": "azure-identity CertificateCredential",
    "app_managed_identity": "azure-identity ManagedIdentityCredential",
    "app_workload_identity": "azure-identity WorkloadIdentityCredential",
    "app_azure_pipelines": "azure-identity AzurePipelinesCredential",
    "directline_token_endpoint": "a Direct Line token from the agent's token endpoint (no sign-in)",
    "directline_secret": "a Direct Line token made from the agent's Direct Line secret",
    "azure_cli": "azure-identity AzureCliCredential (the account of az login)",
    "managed_identity": "azure-identity ManagedIdentityCredential",
    "azure_pipelines": "azure-identity AzurePipelinesCredential",
    "api_key": "an API key",
}
# How an agent's sign-in cards are answered (agent.toml [auth] sign_in, sign_in.py).
CARD_ANSWERS = {
    "sso": "SSO token exchange with the test user's saved sign-in (csevals signin)",
    "token_post": "the token in sso_token, posted to the card's secure address",
    "manual": "a person signs in and types the validation code (never unattended)",
}
# What the agent's app registration needs, from the Copilot Studio client's documentation (PLAN.md 2.3).
USER_HINT = "the app registration needs the delegated permission CopilotStudio.Copilots.Invoke"
APP_HINT = "the app registration needs the application permission CopilotStudio.Copilots.Invoke"


def doctor_command(words):
    """csevals doctor <folder>. Exit code 0: every variable is set; 3: some are not; 2: a mistake."""
    if len(words) != 1:
        print("Usage: csevals doctor <project folder>")
        return exit_codes.CONFIG
    loaded, problems, summary = validate.load_and_check(words[0])
    for problem in problems:
        masking.say(problem)
    if loaded is None:
        return exit_codes.CONFIG
    # On a laptop the values come from the project's .env file; a pipeline's own variables win.
    settings.load_env_file(loaded["folder"])

    masking.say(versions_line())
    # Each part lists the variables it needs, so one variable can show twice; it is counted once.
    missing = []
    for name in loaded["agents"]:
        agent_report(loaded["agents"][name], missing)
    judge_report(loaded["settings"], missing)
    if len(missing) > 0:
        message = validate.how_many(len(missing), "environment variable") + " not set: add them to the"
        masking.say(message + " project's .env file or to the pipeline's variables.")
        return exit_codes.SIGN_IN
    masking.say("Every environment variable the project names is set.")
    return exit_codes.PASSED


def versions_line():
    """The versions of csevals, Python and the packages that talk to agents, judges and Entra ID."""
    line = "csevals " + csevals.__version__ + " · Python " + platform.python_version()
    for package in PACKAGES:
        line = line + " · " + package + " " + version(package)
    return line


def agent_report(agent, missing):
    """Print an agent's transport and sign-in, and its variables (adding the ones not set to missing)."""
    connection = agent["settings"].get("connection", {})
    auth = agent["settings"].get("auth", {})
    method = auth.get("method", "")
    transport = str(connection.get("transport"))
    if transport == "agents_sdk":
        kind = connection.get("agent_type", "published")
        transport = transport + " (cloud " + connection.get("cloud", "Prod") + ", " + kind + " agent)"
    masking.say("Agent " + agent["name"] + ": transport " + transport)
    masking.say("  sign-in " + method + ": " + SIGN_INS.get(method, "unknown"))
    if method.startswith("user_"):
        masking.say("  " + USER_HINT + " (Power Platform API), and public client flows allowed")
    if method.startswith("app_"):
        masking.say("  " + APP_HINT + ", and the agent shared with the app")
    if auth.get("sign_in") in CARD_ANSWERS:
        masking.say("  sign-in cards: " + CARD_ANSWERS[auth["sign_in"]])
    report_variables(variables.agent_variables(agent), missing)

    if agent["side_effects"] is not None:
        sign_in = agent["side_effects"].get("auth", "azure_cli")
        masking.say("  side effects (Dataverse, read only): sign-in " + sign_in + ": " + SIGN_INS[sign_in])
        report_variables(variables.sign_in_variables(agent["side_effects"]), missing)


def judge_report(project_settings, missing):
    """Print the judge in use and its sign-in, and its variables (adding the ones not set to missing)."""
    name = project_settings.get("judge", {}).get("name")
    if name is None:
        return
    judge = project_settings["judges"][name]
    sign_in = judge.get("auth", "azure_cli")
    about = judge["provider"] + ", " + judge.get("deployment", "")
    masking.say("Judge " + name + " (" + about + "): sign-in " + sign_in + ": " + SIGN_INS[sign_in])
    report_variables(variables.sign_in_variables(judge), missing)


def report_variables(names, missing):
    """Say for each variable whether it is set, never its value; add the ones not set to missing (once)."""
    shown = []
    for name in names:
        if name in shown:
            continue
        shown.append(name)
        if os.environ.get(name):
            masking.say("  " + name + ": set")
        else:
            masking.say("  " + name + ": not set")
            if name not in missing:
                missing.append(name)
