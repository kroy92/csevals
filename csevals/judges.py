"""The judges: the AI models that score the chats, built from project.toml [judges.<name>], and the ledger
that counts their tokens, keeps to the run's token budget and saves every call.

Providers: foundry_claude and foundry_gpt (the proof of concept's FoundryClaude and FoundryGPT), and
azure_openai (DeepEval's own AzureOpenAIModel). Sign-in (auth): azure_cli, managed_identity or azure_pipelines
(credentials.py), or api_key. DeepEval needs a judge class with 4 methods: load_model, generate, a_generate
and get_model_name. generate() waits for one answer. a_generate() is the "async" version: DeepEval uses it to
send several questions to the judge at the same time, which makes a run much faster.
Import this module only after settings.quiet_deepeval(), because it imports DeepEval.
"""

import asyncio
import json
from pathlib import Path

from anthropic import AnthropicFoundry, AsyncAnthropicFoundry
from azure.identity import get_bearer_token_provider
from deepeval.models import AzureOpenAIModel, DeepEvalBaseLLM
from openai import AsyncOpenAI, OpenAI

from csevals import credentials, masking, settings
from csevals.exit_codes import BUDGET_USED_UP
from csevals.limits import worker_count
from csevals.validate_basics import did_you_mean

# Longest answer (in tokens) Claude may write. The grounding reason quotes transcript evidence for every
# question, so 1024 was too short and got cut off.
MAX_ANSWER_TOKENS = 4096
# If the judge's service still says "too many requests", wait and try again this many times.
MAX_RETRIES = 10

# This worker's ledger: the tokens its judges used, its share of the token budget (None: no budget), the
# folder the judge calls are saved in (None: not saved), the case being scored and how many of its calls
# were saved.
LEDGER = {"tokens": 0, "max_tokens": None, "folder": None, "case": "", "saved": 0}


def start_ledger(max_tokens_per_run, folder):
    """Start this worker's ledger. Each worker (csevals run -n) gets an equal share of the token budget."""
    LEDGER["tokens"] = 0
    LEDGER["max_tokens"] = None
    if max_tokens_per_run is not None:
        LEDGER["max_tokens"] = max_tokens_per_run // worker_count()
    LEDGER["folder"] = folder


def start_case(name):
    """The judge calls from now on score this case (like quiz-S1-r1), so they are saved under its name."""
    LEDGER["case"] = name
    LEDGER["saved"] = 0


def check_budget():
    """Stop before a judge call when this worker has used up its share of the token budget."""
    limit = LEDGER["max_tokens"]
    if limit is not None and LEDGER["tokens"] >= limit:
        used = str(LEDGER["tokens"]) + " of " + str(limit) + " tokens"
        raise RuntimeError(BUDGET_USED_UP + ": " + used + " for this worker.")


def add_tokens(input_tokens, output_tokens):
    """Count the tokens of one judge call (a GPT judge's reasoning tokens are part of its output)."""
    LEDGER["tokens"] = LEDGER["tokens"] + input_tokens + output_tokens


def save_call(prompt, answer):
    """Save one judge call, its question and its answer (both masked), as judge_calls/<case>-<n>.json."""
    if LEDGER["folder"] is None:
        return
    LEDGER["saved"] = LEDGER["saved"] + 1
    path = Path(LEDGER["folder"]) / (LEDGER["case"] + "-" + str(LEDGER["saved"]) + ".json")
    # A filled-in form (a pydantic model, like score and reason) is saved as its JSON.
    if hasattr(answer, "model_dump_json"):
        answer = answer.model_dump_json()
    call = {"question": masking.mask_text(str(prompt)), "answer": masking.mask_text(str(answer))}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(call, indent=2, ensure_ascii=False), encoding="utf-8")


def count_call(prompt, response, answer):
    """Count a Claude or GPT call (both answers carry input_tokens and output_tokens) and save it."""
    if response.usage is not None:
        add_tokens(response.usage.input_tokens, response.usage.output_tokens)
    save_call(prompt, answer)


def filled_in(answer):
    """The judge's filled-in form. Stop with an error if it is missing."""
    if answer is None:
        raise ValueError("The judge did not return a structured evaluation result.")
    return answer


def make_judge(project_settings):
    """Build the judge named in [judge] of project.toml, with this worker's share of its parallel calls."""
    name = project_settings["judge"]["name"]
    judges = project_settings.get("judges", {})
    if name not in judges:
        raise ValueError("Unknown judge '" + name + "'" + did_you_mean(name, list(judges)))
    table = judges[name]
    url = settings.get_value(table["url"]).rstrip("/")
    # Each worker may make its share of the judge's parallel calls (at least 1), so together they keep it.
    calls = table.get("parallel_calls", 2) // worker_count()
    if calls < 1:
        calls = 1

    if table["provider"] == "foundry_claude":
        api_key, token_provider = sign_in(table, credentials.FOUNDRY_SCOPE)
        return FoundryClaude(url + "/anthropic", table["deployment"], api_key, token_provider, calls)
    if table["provider"] == "foundry_gpt":
        api_key, token_provider = sign_in(table, credentials.FOUNDRY_SCOPE)
        reasoning = table.get("reasoning", "max")
        gpt_url = url + "/openai/v1/"
        return FoundryGPT(gpt_url, table["deployment"], reasoning, api_key, token_provider, calls)
    if table["provider"] == "azure_openai":
        api_key, token_provider = sign_in(table, credentials.COGNITIVE_SERVICES_SCOPE)
        version = table["api_version"]
        return AzureOpenAIJudge(url, table["deployment"], version, api_key, token_provider, calls)
    raise ValueError("Unknown judge provider '" + str(table["provider"]) + "'")


def sign_in(table, scope):
    """The judge's sign-in: (API key, None) for auth = "api_key", else (None, Entra ID token provider)."""
    if table.get("auth", "azure_cli") == "api_key":
        return settings.get_secret(table["api_key"]), None
    # The token provider asks the credential for a new token whenever the old one runs out.
    return None, get_bearer_token_provider(credentials.credential_for(table), scope)


class FoundryClaude(DeepEvalBaseLLM):
    """A Claude judge (for example claude-opus-5-5-1) on a Foundry resource."""

    def __init__(self, base_url, deployment_name, api_key, token_provider, parallel_calls):
        # Sign-in: make_judge gives either an API key or an Entra ID token provider; the other one is None.
        self.deployment_name = deployment_name
        self.parallel_calls = parallel_calls
        self.client = AnthropicFoundry(
            base_url=base_url,
            api_key=api_key,
            azure_ad_token_provider=token_provider,
            max_retries=MAX_RETRIES,
        )
        self.async_client = AsyncAnthropicFoundry(
            base_url=base_url,
            api_key=api_key,
            azure_ad_token_provider=token_provider,
            max_retries=MAX_RETRIES,
        )
        # Only parallel_calls calls may be "inside" at once; the rest wait their turn.
        self.call_limit = asyncio.Semaphore(parallel_calls)
        super().__init__(deployment_name)

    def load_model(self):
        return self.client

    def generate(self, prompt, schema=None):
        """Send the prompt to Claude: the filled-in form when DeepEval gives one (schema), else plain text."""
        check_budget()
        messages = [{"role": "user", "content": prompt}]
        if schema is not None:
            response = self.client.messages.parse(
                model=self.deployment_name,
                max_tokens=MAX_ANSWER_TOKENS,
                messages=messages,
                output_format=schema,
            )
            count_call(prompt, response, response.parsed_output)
            return filled_in(response.parsed_output)
        response = self.client.messages.create(
            model=self.deployment_name, max_tokens=MAX_ANSWER_TOKENS, messages=messages
        )
        answer = text_of(response)
        count_call(prompt, response, answer)
        return answer

    async def a_generate(self, prompt, schema=None):
        """Same as generate(), but does not block, so a few calls can run together."""
        check_budget()
        messages = [{"role": "user", "content": prompt}]
        # Wait here until fewer than parallel_calls calls are running.
        async with self.call_limit:
            if schema is not None:
                response = await self.async_client.messages.parse(
                    model=self.deployment_name,
                    max_tokens=MAX_ANSWER_TOKENS,
                    messages=messages,
                    output_format=schema,
                )
                count_call(prompt, response, response.parsed_output)
                return filled_in(response.parsed_output)
            response = await self.async_client.messages.create(
                model=self.deployment_name, max_tokens=MAX_ANSWER_TOKENS, messages=messages
            )
            answer = text_of(response)
            count_call(prompt, response, answer)
            return answer

    def get_model_name(self):
        return self.deployment_name


def text_of(response):
    """Join all the text parts of Claude's answer into one string."""
    answer = ""
    for block in response.content:
        if block.type == "text":
            answer = answer + block.text
    return answer


class FoundryGPT(DeepEvalBaseLLM):
    """A GPT judge (for example gpt-6.2-astra) on a Foundry resource."""

    def __init__(self, base_url, deployment_name, reasoning_effort, api_key, token_provider, parallel_calls):
        self.deployment_name = deployment_name
        self.reasoning_effort = reasoning_effort
        self.parallel_calls = parallel_calls
        if api_key is not None:
            self.client = OpenAI(base_url=base_url, api_key=api_key, max_retries=MAX_RETRIES)
            self.async_client = AsyncOpenAI(base_url=base_url, api_key=api_key, max_retries=MAX_RETRIES)
        else:
            # The OpenAI client asks token_provider for a fresh token on every call.
            self.client = OpenAI(base_url=base_url, api_key=token_provider, max_retries=MAX_RETRIES)

            # The async OpenAI client needs an async version of the same token function.
            async def async_token_provider():
                return token_provider()

            self.async_client = AsyncOpenAI(
                base_url=base_url, api_key=async_token_provider, max_retries=MAX_RETRIES
            )
        # Only parallel_calls calls may be "inside" at once; the rest wait their turn.
        self.call_limit = asyncio.Semaphore(parallel_calls)
        super().__init__(deployment_name)

    def load_model(self):
        return self.client

    def generate(self, prompt, schema=None):
        """Send the prompt to GPT: the filled-in form when DeepEval gives one (schema), else plain text."""
        check_budget()
        reasoning = {"effort": self.reasoning_effort}
        if schema is not None:
            response = self.client.responses.parse(
                model=self.deployment_name, input=prompt, reasoning=reasoning, text_format=schema
            )
            count_call(prompt, response, response.output_parsed)
            return filled_in(response.output_parsed)
        response = self.client.responses.create(model=self.deployment_name, input=prompt, reasoning=reasoning)
        count_call(prompt, response, response.output_text)
        return response.output_text

    async def a_generate(self, prompt, schema=None):
        """Same as generate(), but does not block, so a few calls can run together."""
        check_budget()
        reasoning = {"effort": self.reasoning_effort}
        # Wait here until fewer than parallel_calls calls are running.
        async with self.call_limit:
            if schema is not None:
                response = await self.async_client.responses.parse(
                    model=self.deployment_name, input=prompt, reasoning=reasoning, text_format=schema
                )
                count_call(prompt, response, response.output_parsed)
                return filled_in(response.output_parsed)
            response = await self.async_client.responses.create(
                model=self.deployment_name, input=prompt, reasoning=reasoning
            )
            count_call(prompt, response, response.output_text)
            return response.output_text

    def get_model_name(self):
        return self.deployment_name + " (reasoning: " + self.reasoning_effort + ")"


class AzureOpenAIJudge(AzureOpenAIModel):
    """DeepEval's own Azure OpenAI judge. It also keeps to its parallel calls, the budget and the ledger."""

    def __init__(self, base_url, deployment_name, api_version, api_key, token_provider, parallel_calls):
        self.parallel_calls = parallel_calls
        self.call_limit = asyncio.Semaphore(parallel_calls)
        super().__init__(
            model=deployment_name,
            deployment_name=deployment_name,
            base_url=base_url,
            api_version=api_version,
            api_key=api_key,
            azure_ad_token_provider=token_provider,
        )

    def generate(self, prompt, schema=None):
        """Ask the judge through DeepEval and save the call. Gives back (answer, cost), as DeepEval does."""
        check_budget()
        answer, cost = super().generate(prompt, schema=schema)
        save_call(prompt, answer)
        return answer, cost

    async def a_generate(self, prompt, schema=None):
        """Same as generate(), but does not block, so a few calls can run together."""
        check_budget()
        # Wait here until fewer than parallel_calls calls are running.
        async with self.call_limit:
            answer, cost = await super().a_generate(prompt, schema=schema)
        save_call(prompt, answer)
        return answer, cost

    def calculate_cost(self, input_tokens, output_tokens, audio_input_tokens=0):
        """DeepEval calls this after every answer with the tokens it used, so they are counted here."""
        add_tokens(input_tokens, output_tokens)
        return super().calculate_cost(input_tokens, output_tokens, audio_input_tokens)
