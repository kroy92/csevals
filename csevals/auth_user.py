"""Sign in as the agent's test user (agent.toml [auth] user), for agents set to "Authenticate with Microsoft",
and for agents whose sign-in cards are answered by SSO ([auth] sign_in = "sso", sign_in.py).

This is the proof of concept's agent_chat.get_token, made general. The methods (agent.toml [auth] method):
- user_device_code: the saved sign-in, or else a device code (open a web page, type the code, sign in);
- user_browser: the saved sign-in, or else a browser window (only on a desktop);
- user_cached: only the saved sign-in, for pipelines; csevals signin saves it once.
The sign-in is saved encrypted (on Windows with DPAPI, so only this Windows account can read it), in one file
per project, agent and user, outside the project folder. Only the test user's account is ever used: a new
sign-in with any other account is refused. Nothing is printed except Microsoft's device-code message.
"""

import hashlib
import os
from pathlib import Path

import msal
from msal_extensions import PersistedTokenCache, build_encrypted_persistence

from csevals import settings

USER_METHODS = ["user_device_code", "user_browser", "user_cached"]
# The Microsoft Entra ID sign-in host of each cloud. GCC ("Gov") signs in worldwide; GCC High and DoD do not.
SIGN_IN_HOSTS = {
    "Prod": "login.microsoftonline.com",
    "FirstRelease": "login.microsoftonline.com",
    "Gov": "login.microsoftonline.com",
    "High": "login.microsoftonline.us",
    "DoD": "login.microsoftonline.us",
    "Mooncake": "login.partner.microsoftonline.cn",
}


def get_token(agent, project_folder, scope, may_ask):
    """A token for scope, for the agent's test user. may_ask=False uses only the saved sign-in."""
    auth = agent["settings"]["auth"]
    user = settings.get_value(auth["user"])
    app = sign_in_app(agent, project_folder, user, scope)

    # Step 1: the saved sign-in of the test user, never of any other account (the proof of concept took
    # whichever account came first).
    accounts = app.get_accounts(username=user)
    if len(accounts) > 0:
        result = app.acquire_token_silent([scope], account=accounts[0])
        # MSAL gives back None, or a result without a token, when the saved sign-in can't be used any more.
        if result and "access_token" in result:
            return result["access_token"]
    if not may_ask:
        message = "sign-in: there is no saved sign-in for the agent's test user, or it has expired; "
        raise RuntimeError(message + "run csevals signin")

    # Step 2: a new sign-in, then make sure it was the test user.
    if auth["method"] == "user_browser":
        result = app.acquire_token_interactive([scope], login_hint=user)
    else:
        result = device_code_sign_in(app, scope)
    return checked_token(app, result, user)


def device_code_sign_in(app, scope):
    """Sign in with a device code: show Microsoft's message (a web page and a code), then wait for it."""
    flow = app.initiate_device_flow(scopes=[scope])
    if "user_code" not in flow:
        reason = str(flow.get("error_description"))
        raise RuntimeError("sign-in: the device-code sign-in did not start: " + reason)
    # flush: in a pipeline's log the message must show at once, while csevals waits for the sign-in.
    print(flow["message"], flush=True)
    return app.acquire_token_by_device_flow(flow)


def checked_token(app, result, user):
    """The token of a new sign-in, if it was the test user's. Another account is refused and forgotten."""
    if "access_token" not in result:
        raise RuntimeError("sign-in: " + str(result.get("error_description", result.get("error"))))
    signed_in = result.get("id_token_claims", {}).get("preferred_username", "")
    if signed_in.lower() != user.lower():
        # Forget that account, so a later run can't pick up its saved sign-in either.
        for account in app.get_accounts(username=signed_in):
            app.remove_account(account)
        message = "sign-in: that was another account than the test user (agent.toml [auth] user); "
        raise RuntimeError(message + "sign in again as the test user")
    return result["access_token"]


def sign_in_app(agent, project_folder, user, scope):
    """The MSAL app that signs the test user in for scope, with its own encrypted cache file."""
    auth = agent["settings"]["auth"]
    tenant_id = auth.get("tenant_id")
    client_id = auth.get("client_id")
    # With SSO the test client app (not the agent's own app) asks for a token to the Token exchange URL.
    # An Agents SDK agent with SSO needs both: its own app for the chat, the test client app for the card.
    if auth.get("sign_in") == "sso" and scope == settings.get_value(auth["sso_scope"]):
        tenant_id = auth["sso_tenant_id"]
        client_id = auth["sso_client_id"]
    authority = "https://" + sign_in_host(agent) + "/" + settings.get_value(tenant_id)
    cache = token_cache(cache_path(project_folder, agent["name"], user))
    return msal.PublicClientApplication(settings.get_value(client_id), authority=authority, token_cache=cache)


def sign_in_host(agent):
    """The sign-in host for the agent's cloud, or the [auth] authority_host the project gives."""
    auth = agent["settings"]["auth"]
    if "authority_host" in auth:
        return auth["authority_host"]
    cloud = agent["settings"].get("connection", {}).get("cloud", "Prod")
    if cloud not in SIGN_IN_HOSTS:
        message = "sign-in: csevals doesn't know the sign-in host of cloud " + cloud
        raise RuntimeError(message + "; set authority_host in agent.toml [auth]")
    return SIGN_IN_HOSTS[cloud]


def cache_path(project_folder, agent_name, user):
    """The cache file of one project, agent and user, named by a fingerprint that shows no e-mail address."""
    # Outside the project folder, so a saved sign-in is never shared or committed by mistake.
    root = Path.home() / ".csevals"
    if os.environ.get("LOCALAPPDATA"):
        root = Path(os.environ["LOCALAPPDATA"]) / "csevals"
    # sha256 turns the text into a fingerprint: the same text always gives the same name.
    key = str(Path(project_folder).resolve()) + "|" + agent_name + "|" + user.lower()
    return root / "sign-ins" / (hashlib.sha256(key.encode("utf-8")).hexdigest()[:24] + ".bin")


def token_cache(path):
    """The encrypted token cache in path (msal-extensions makes its folder when it first saves)."""
    return PersistedTokenCache(build_encrypted_persistence(str(path)))
