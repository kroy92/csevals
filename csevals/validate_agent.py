"""Check an agent's agent.toml: known settings, allowed values, and env: for every ID and secret. This is also
where the ways an agent signs in are listed: what each one needs, which transport goes with it, and how its
sign-in cards are answered ([auth] sign_in).
"""

from csevals.validate_basics import SEVERITIES, check_choice, check_env, check_keys, check_schema, table_at

AGENT_KEYS = [
    "schema",
    "name",
    "chatbot_role",
    "relevant_topics",
    "connection",
    "auth",
    "defaults",
    "case_files",
    "triage",
    "privacy",
    "builtin_eval",
]
CONNECTION_KEYS = [
    "transport",
    "cloud",
    "agent_type",
    "environment_id",
    "schema_name",
    "connection_url",
    "custom_cloud",
    "token_endpoint",
    "region",
    "locale",
    "turn_timeout_s",
    "quiet_s",
]
AUTH_KEYS = [
    "method",
    "tenant_id",
    "client_id",
    "user",
    "authority_host",
    "secret",
    "certificate",
    "service_connection_id",
    "sign_in",
    "sso_tenant_id",
    "sso_client_id",
    "sso_scope",
    "sso_token",
]
DEFAULTS_KEYS = ["journey", "metrics", "repeats", "severity"]
# csevals builtin-eval (builtin_eval.py): where the agent is, and the maker who runs its test sets.
BUILTIN_EVAL_KEYS = ["environment_id", "bot_id", "tenant_id", "client_id", "user", "dataverse_url"]
TRIAGE_KEYS = ["critical_phrases"]
PRIVACY_KEYS = ["mask_names_from", "share_chat_text"]

TRANSPORTS = ["agents_sdk", "directline"]
# Every way an agent signs in (agent.toml [auth] method): the [auth] settings it needs, and what it signs in
# with, as csevals doctor shows it. user_ methods sign in the agent's test user (auth_user.py), app_ methods
# the agent's app (credentials.py), and directline_ methods get a Direct Line token (no sign-in).
USER_NEEDS = ["tenant_id", "client_id", "user"]
AUTH_METHODS = {
    "user_device_code": {
        "needs": USER_NEEDS,
        "uses": "MSAL: a device code once, then the saved sign-in (csevals signin)",
    },
    "user_browser": {
        "needs": USER_NEEDS,
        "uses": "MSAL: a browser window once, then the saved sign-in (csevals signin)",
    },
    "user_cached": {
        "needs": USER_NEEDS,
        "uses": "MSAL: only the sign-in that csevals signin saved on this computer",
    },
    "app_secret": {
        "needs": ["tenant_id", "client_id", "secret"],
        "uses": "azure-identity ClientSecretCredential",
    },
    "app_certificate": {
        "needs": ["tenant_id", "client_id", "certificate"],
        "uses": "azure-identity CertificateCredential",
    },
    "app_managed_identity": {"needs": [], "uses": "azure-identity ManagedIdentityCredential"},
    "app_workload_identity": {
        "needs": ["tenant_id", "client_id"],
        "uses": "azure-identity WorkloadIdentityCredential",
    },
    "app_azure_pipelines": {
        "needs": ["tenant_id", "client_id", "service_connection_id"],
        "uses": "azure-identity AzurePipelinesCredential",
    },
    "directline_token_endpoint": {
        "needs": [],
        "uses": "a Direct Line token from the agent's token endpoint (no sign-in)",
    },
    "directline_secret": {
        "needs": ["secret"],
        "uses": "a Direct Line token made from the agent's Direct Line secret",
    },
}
# Every way the agent's sign-in cards can be answered (agent.toml [auth] sign_in, sign_in.py).
SIGN_IN = {
    "sso": {
        "needs": ["sso_tenant_id", "sso_client_id", "sso_scope", "user"],
        "uses": "SSO token exchange with the test user's saved sign-in (csevals signin)",
    },
    "token_post": {
        "needs": ["sso_token"],
        "uses": "the token in sso_token, posted to the card's secure address",
    },
    "manual": {"needs": [], "uses": "a person signs in and types the validation code (never unattended)"},
}
# The Microsoft Entra ID sign-in host of each cloud. GCC ("Gov") signs in worldwide; GCC High and DoD do not.
SIGN_IN_HOSTS = {
    "Prod": "login.microsoftonline.com",
    "FirstRelease": "login.microsoftonline.com",
    "Gov": "login.microsoftonline.com",
    "High": "login.microsoftonline.us",
    "DoD": "login.microsoftonline.us",
    "Mooncake": "login.partner.microsoftonline.cn",
}
CLOUDS = ["Prod", "FirstRelease", "Gov", "GovFR", "High", "DoD", "Mooncake", "Ex", "Rx", "Other"]
AGENT_TYPES = ["published", "prebuilt"]

# These name an agent, a user or a secret, so they must come from environment variables.
MUST_USE_ENV = [
    "environment_id",
    "schema_name",
    "connection_url",
    "token_endpoint",
    "tenant_id",
    "client_id",
    "user",
    "secret",
    "certificate",
    "service_connection_id",
    "sso_tenant_id",
    "sso_client_id",
    "sso_scope",
    "sso_token",
    "bot_id",
    "dataverse_url",
]


def check_agent_file(agent, problems):
    """Check one agent.toml, table by table."""
    settings = agent["settings"]
    where = "agents/" + agent["name"] + "/agent.toml"
    check_keys(where, settings, AGENT_KEYS, problems)
    check_schema(where, settings, problems)

    connection = table_at(where, settings, "connection", problems)
    here = where + " [connection]"
    check_keys(here, connection, CONNECTION_KEYS, problems)
    check_choice(here + " transport", connection.get("transport"), TRANSPORTS, problems)
    check_choice(here + " cloud", connection.get("cloud", "Prod"), CLOUDS, problems)
    if connection.get("cloud") == "Other" and "custom_cloud" not in connection:
        problems.append(here + ': cloud = "Other" needs custom_cloud, the host of its Power Platform API')
    check_choice(here + " agent_type", connection.get("agent_type", "published"), AGENT_TYPES, problems)
    check_env(here, connection, MUST_USE_ENV, problems)

    auth = table_at(where, settings, "auth", problems)
    here = where + " [auth]"
    check_keys(here, auth, AUTH_KEYS, problems)
    check_choice(here + " method", auth.get("method"), list(AUTH_METHODS), problems)
    if "sign_in" in auth:
        check_choice(here + " sign_in", auth["sign_in"], list(SIGN_IN), problems)
    check_env(here, auth, MUST_USE_ENV, problems)
    check_sign_in(here, auth, connection.get("cloud", "Prod"), problems)
    check_transport(where, connection, auth, problems)

    defaults = table_at(where, settings, "defaults", problems)
    check_keys(where + " [defaults]", defaults, DEFAULTS_KEYS, problems)
    check_choice(where + " [defaults] severity", defaults.get("severity", "major"), SEVERITIES, problems)

    check_keys(where + " [triage]", table_at(where, settings, "triage", problems), TRIAGE_KEYS, problems)
    check_keys(where + " [privacy]", table_at(where, settings, "privacy", problems), PRIVACY_KEYS, problems)

    if "builtin_eval" in settings:
        here = where + " [builtin_eval]"
        builtin = table_at(where, settings, "builtin_eval", problems)
        check_keys(here, builtin, BUILTIN_EVAL_KEYS, problems)
        for key in BUILTIN_EVAL_KEYS:
            if key not in builtin:
                problems.append(here + ": csevals builtin-eval needs " + key)
        check_env(here, builtin, MUST_USE_ENV, problems)


def check_sign_in(where, auth, cloud, problems):
    """The settings a sign-in method and a sign_in need, and a known sign-in host for a user's sign-in."""
    method = str(auth.get("method"))
    if method in AUTH_METHODS:
        for key in AUTH_METHODS[method]["needs"]:
            if key not in auth:
                problems.append(where + ": " + method + " needs " + key)
    mode = auth.get("sign_in")
    if mode in SIGN_IN:
        for key in SIGN_IN[mode]["needs"]:
            if key not in auth:
                problems.append(where + ": sign_in " + mode + " needs " + key)
    # csevals knows the sign-in host of the main clouds; for the others the project has to give it.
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
