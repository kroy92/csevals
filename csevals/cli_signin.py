"""csevals signin: sign in once as each agent's test user, and save the sign-in for later runs."""

from csevals import auth_user, exit_codes, masking, settings, validate
from csevals.transport_sdk import token_scope


def run_signin(words):
    """csevals signin <folder> [--agent A]: sign in once as each agent's test user, and save the sign-in."""
    if len(words) == 0 or (len(words) > 1 and (len(words) != 3 or words[1] != "--agent")):
        print("Usage: csevals signin <project folder> [--agent name]")
        return exit_codes.CONFIG
    loaded, problems, summary = validate.load_and_check(words[0])
    for problem in problems:
        masking.say(problem)
    if loaded is None:
        return exit_codes.CONFIG
    # On a laptop the env: values come from the project's .env file; a pipeline's own variables win.
    settings.load_env_file(loaded["folder"])
    chosen = list(loaded["agents"])
    if len(words) == 3:
        if words[2] not in loaded["agents"]:
            masking.say("No agent " + words[2] + " in this project.")
            return exit_codes.CONFIG
        chosen = [words[2]]

    for name in chosen:
        agent = loaded["agents"][name]
        scopes = user_scopes(agent)
        if len(scopes) == 0:
            method = agent["settings"]["auth"]["method"]
            masking.say("Agent " + name + " signs in with " + method + ": there is no user sign-in to save.")
            continue
        try:
            # Each scope is its own sign-in (another app), so an entry may show two device codes.
            for scope in scopes:
                auth_user.get_token(agent, loaded["folder"], scope, True)
        except RuntimeError as error:
            masking.say(str(error))
            return exit_codes.SIGN_IN
        masking.say("Signed in for agent " + name + ". csevals run will use this saved sign-in.")
    return exit_codes.PASSED


def user_scopes(agent):
    """What csevals signin signs the test user in for: the agent, and with SSO its Token exchange URL."""
    auth = agent["settings"]["auth"]
    scopes = []
    if auth["method"] in auth_user.USER_METHODS:
        scopes.append(token_scope(agent["settings"]["connection"]))
    if auth.get("sign_in") == "sso":
        scopes.append(settings.get_value(auth["sso_scope"]))
    return scopes
