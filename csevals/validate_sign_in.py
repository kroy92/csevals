"""Check an agent's sign-in settings: what each sign-in method needs, which transport goes with it, and
how its sign-in cards are answered ([auth] sign_in)."""

from csevals.auth_user import SIGN_IN_HOSTS

# The [auth] settings each sign-in method needs (a token endpoint is in [connection], see check_transport).
USER_NEEDS = ["tenant_id", "client_id", "user"]
METHOD_NEEDS = {
    "user_device_code": USER_NEEDS,
    "user_browser": USER_NEEDS,
    "user_cached": USER_NEEDS,
    "app_secret": ["tenant_id", "client_id", "secret"],
    "app_certificate": ["tenant_id", "client_id", "certificate"],
    "app_managed_identity": [],
    "app_workload_identity": ["tenant_id", "client_id"],
    "app_azure_pipelines": ["tenant_id", "client_id", "service_connection_id"],
    "directline_token_endpoint": [],
    "directline_secret": ["secret"],
}
# The [auth] settings each way of answering a sign-in card needs (sign_in.py).
SIGN_IN_NEEDS = {
    "sso": ["sso_tenant_id", "sso_client_id", "sso_scope", "user"],
    "token_post": ["sso_token"],
    "manual": [],
}


def check_sign_in(where, auth, cloud, problems):
    """The settings a sign-in method and a sign_in need, and a known sign-in host for a user's sign-in."""
    method = str(auth.get("method"))
    for key in METHOD_NEEDS.get(method, []):
        if key not in auth:
            problems.append(where + ": " + method + " needs " + key)
    mode = auth.get("sign_in")
    for key in SIGN_IN_NEEDS.get(mode, []):
        if key not in auth:
            problems.append(where + ": sign_in " + mode + " needs " + key)
    # auth_user.py knows the sign-in host of the main clouds; for the others the project has to give it.
    signs_in_user = method.startswith("user_") or mode == "sso"
    if signs_in_user and cloud not in SIGN_IN_HOSTS and "authority_host" not in auth:
        problems.append(where + ": cloud " + cloud + " needs authority_host, the host users sign in at")


def check_transport(where, connection, auth, problems):
    """Check that the transport and the sign-in method match, and that Direct Line has what it needs."""
    method = str(auth.get("method"))
    transport = connection.get("transport")
    if transport == "directline" and not method.startswith("directline_"):
        message = ": transport directline needs method directline_token_endpoint or directline_secret"
        problems.append(where + message)
    if transport == "agents_sdk" and method.startswith("directline_"):
        problems.append(where + ": method " + method + ' needs transport = "directline"')
    if method == "directline_token_endpoint" and "token_endpoint" not in connection:
        problems.append(where + ": method directline_token_endpoint needs token_endpoint in [connection]")
    # The region is found from the token endpoint's address, so a secret alone can't find it.
    if connection.get("region") == "auto" and "token_endpoint" not in connection:
        problems.append(where + ': region = "auto" needs token_endpoint in [connection]')
    # After a token is posted the agent's answer is read without sending anything, and only Direct Line can
    # do that. An agent set to "Authenticate manually" sends its sign-in cards over both transports.
    if auth.get("sign_in") == "token_post" and transport != "directline":
        problems.append(where + ': sign_in = "token_post" needs transport = "directline"')
