"""Check an agent's agent.toml: known settings, allowed values, and env: for every ID and secret."""

from csevals.validate_basics import SEVERITIES, check_choice, check_env, check_keys, check_schema, table_at
from csevals.validate_sign_in import check_sign_in, check_transport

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
AUTH_METHODS = [
    "user_device_code",
    "user_browser",
    "user_cached",
    "app_secret",
    "app_certificate",
    "app_managed_identity",
    "app_workload_identity",
    "app_azure_pipelines",
    "directline_token_endpoint",
    "directline_secret",
]
SIGN_IN = ["sso", "token_post", "manual"]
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
    check_choice(here + " method", auth.get("method"), AUTH_METHODS, problems)
    if "sign_in" in auth:
        check_choice(here + " sign_in", auth["sign_in"], SIGN_IN, problems)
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
