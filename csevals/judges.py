"""Build the run's judge from project.toml (judge_preflight.py checks it before a run).

Judge providers: foundry_claude and foundry_gpt (the proof of concept's judges) and azure_openai
(DeepEval's own AzureOpenAIModel). Sign-in: azure_cli, managed_identity, azure_pipelines or api_key.
The judges import DeepEval, so import this module only after settings.quiet_deepeval() has run.
"""

from azure.identity import get_bearer_token_provider

from csevals import judge_ledger, settings
from csevals.credentials import credential_for
from csevals.judge_azure_openai import AzureOpenAIJudge
from csevals.judge_claude import FoundryClaude
from csevals.judge_gpt import FoundryGPT
from csevals.judge_preflight import AZURE_OPENAI_SCOPE, FOUNDRY_SCOPE
from csevals.validate_basics import did_you_mean


def make_judge(project_settings):
    """Build the judge named in [judge] of project.toml, with this worker's share of its parallel calls."""
    name = project_settings["judge"]["name"]
    judges = project_settings.get("judges", {})
    if name not in judges:
        raise ValueError("Unknown judge '" + name + "'" + did_you_mean(name, list(judges)))
    table = judges[name]
    url = settings.get_value(table["url"]).rstrip("/")
    calls = judge_ledger.calls_per_worker(table.get("parallel_calls", 2))

    if table["provider"] == "foundry_claude":
        api_key, token_provider = sign_in(table, FOUNDRY_SCOPE)
        return FoundryClaude(name, url + "/anthropic", table["deployment"], api_key, token_provider, calls)
    if table["provider"] == "foundry_gpt":
        api_key, token_provider = sign_in(table, FOUNDRY_SCOPE)
        reasoning = table.get("reasoning", "max")
        gpt_url = url + "/openai/v1/"
        return FoundryGPT(name, gpt_url, table["deployment"], reasoning, api_key, token_provider, calls)
    if table["provider"] == "azure_openai":
        api_key, token_provider = sign_in(table, AZURE_OPENAI_SCOPE)
        version = table["api_version"]
        return AzureOpenAIJudge(name, url, table["deployment"], version, api_key, token_provider, calls)
    raise ValueError("Unknown judge provider '" + str(table["provider"]) + "'")


def sign_in(table, scope):
    """The judge's sign-in: (API key, None) for auth = "api_key", else (None, Entra ID token provider)."""
    if table.get("auth", "azure_cli") == "api_key":
        return settings.get_secret(table["api_key"]), None
    # The token provider asks the credential for a new token whenever the old one runs out.
    return None, get_bearer_token_provider(credential_for(table), scope)
