"""The preflight: before a live run's first chat, check what the run needs, so a problem stops it at once with
its own exit code (exit_codes.py). Nothing here opens a chat or uses a judge's tokens.
- Every environment variable the project uses is set (3).
- Each agent's sign-in gives a token: MSAL, azure-identity or Direct Line (3, or 4 when a service can't be
  reached). Its sign-in cards can be answered: an SSO sign-in is saved, a manual one has a person (3).
  Its side effects' Dataverse sign-in gives a token (3).
- The judge's settings are complete, and its service takes its sign-in: it lists its models (3, or 4).
- A judge token budget is set (5).
"""

import os

from azure.core.exceptions import ClientAuthenticationError

from csevals import (
    auth_app,
    auth_user,
    dataverse,
    exit_codes,
    judge_preflight,
    masking,
    settings,
    sign_in,
    transport_directline,
    transport_sdk,
    variables,
)


def run_preflight(loaded, attended):
    """Run the preflight on a loaded project, print what it finds, and give back the exit code."""
    # On a laptop the values come from the project's .env file; a pipeline's own variables win.
    settings.load_env_file(loaded["folder"])
    codes = []
    for code, words in preflight(loaded, attended):
        masking.say(words)
        codes.append(code)
    if len(codes) == 0:
        masking.say("Preflight OK: the variables are set, the sign-ins work, the judge and budget are ready.")
    return exit_codes.first_to_fix(codes)


def preflight(loaded, attended):
    """Check a project before its first chat. Gives back the problems, each as [exit code, words]."""
    problems = []
    for name in variables.not_set(loaded):
        problems.append([exit_codes.SIGN_IN, "The environment variable " + name + " is not set."])
    # Without its variables no sign-in can work, so the rest waits until they are set.
    if len(problems) > 0:
        return problems

    for name in loaded["agents"]:
        check_agent(loaded["agents"][name], loaded["folder"], attended, problems)
    judge_found = judge_preflight.judge_problems(loaded["settings"])
    for words in judge_found:
        problems.append([exit_codes.SIGN_IN, words])
    # The judge's service is asked only when the judge's settings are complete.
    if len(judge_found) == 0:
        problem = judge_preflight.service_problem(loaded["settings"])
        if problem != "":
            where = "Judge " + loaded["settings"]["judge"]["name"] + ": "
            problems.append([exit_codes.problem_code(problem), where + problem])
    if not loaded["settings"].get("judge", {}).get("max_tokens_per_run"):
        message = "project.toml [judge]: a live run needs max_tokens_per_run, the judge's token budget"
        problems.append([exit_codes.BUDGET, message])
    return problems


def agent_problems(agent, project_folder, attended):
    """What would stop one chat with one agent (csevals record): its variables, then its sign-in."""
    problems = []
    for name in variables.agent_variables(agent):
        if not os.environ.get(name):
            problems.append([exit_codes.SIGN_IN, "The environment variable " + name + " is not set."])
    if len(problems) == 0:
        check_sign_in(agent, project_folder, attended, problems)
    return problems


def check_agent(agent, project_folder, attended, problems):
    """Sign in to an agent and its side effects' Dataverse, as its chats will, and add any problem found."""
    check_sign_in(agent, project_folder, attended, problems)
    # The side effects' Dataverse sign-in (for azure_cli: az login), without reading any rows.
    if agent["side_effects"] is not None:
        try:
            dataverse.sign_in(agent["side_effects"])
        except ClientAuthenticationError as error:
            message = "side effects (Dataverse): sign-in: " + str(error).splitlines()[0]
            problems.append([exit_codes.SIGN_IN, "Agent " + agent["name"] + ": " + message])


def check_sign_in(agent, project_folder, attended, problems):
    """Sign in to an agent as its chats will, without opening one, and add any problem found."""
    where = "Agent " + agent["name"] + ": "
    auth = agent["settings"]["auth"]
    if auth.get("sign_in") == "manual" and not attended:
        message = "manual sign-in needs a person at the keyboard and no parallel workers"
        problems.append([exit_codes.SIGN_IN, where + message])
    try:
        agent_token(agent, project_folder, attended)
        if auth.get("sign_in") == "sso":
            sign_in.chat_sign_in(agent, project_folder)  # the saved SSO sign-in, never asked for here
    except RuntimeError as error:
        problems.append([exit_codes.problem_code(str(error)), where + str(error)])


def agent_token(agent, project_folder, attended):
    """Get the token a chat with this agent starts with, by its agent.toml [auth] method."""
    connection = agent["settings"]["connection"]
    method = agent["settings"]["auth"]["method"]
    if method in auth_user.USER_METHODS:
        # A missing sign-in is asked for now, before any worker starts, if a person is there to answer.
        # user_cached never asks: it is for pipelines, where csevals signin was run once beforehand.
        may_ask = attended and method != "user_cached"
        auth_user.get_token(agent, project_folder, transport_sdk.token_scope(connection), may_ask)
    elif method in auth_app.APP_METHODS:
        auth_app.get_token(agent, transport_sdk.token_scope(connection))
    else:
        transport_directline.new_token(connection, agent["settings"]["auth"])
