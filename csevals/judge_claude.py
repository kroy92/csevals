"""Claude as a judge on Azure AI Foundry: the proof of concept's FoundryClaude, plus the ledger.

DeepEval needs a class with 4 methods: load_model, generate, a_generate, get_model_name.
generate() waits for one answer. a_generate() is the "async" version: DeepEval uses it
to send many questions to the judge at the same time, which makes a run much faster.
"""

import asyncio

from anthropic import AnthropicFoundry, AsyncAnthropicFoundry
from deepeval.models import DeepEvalBaseLLM

from csevals import judge_ledger

# Longest answer (in tokens) the judge may write. The grounding reason quotes
# transcript evidence for every question, so 1024 was too short and got cut off.
MAX_ANSWER_TOKENS = 4096

# If Foundry still says "too many requests", wait and try again this many times.
MAX_RETRIES = 10


def filled_in_answer(answer):
    """Give back the judge's filled-in answer. Stop with an error if it is missing."""
    if answer is None:
        raise ValueError("The judge did not return a structured evaluation result.")
    return answer


def join_text(response):
    """Join all the text parts of Claude's answer into one string."""
    answer = ""
    for block in response.content:
        if block.type == "text":
            answer = answer + block.text
    return answer


def count_call(judge_name, prompt, response, answer):
    """Put one call in the ledger. Claude's usage says how many tokens went in and came out."""
    input_tokens = 0
    output_tokens = 0
    if response.usage is not None:
        input_tokens = response.usage.input_tokens
        output_tokens = response.usage.output_tokens
    judge_ledger.add_usage(judge_name, input_tokens, output_tokens, 0)
    judge_ledger.save_call(judge_name, prompt, answer)


class FoundryClaude(DeepEvalBaseLLM):
    """A Claude judge (for example claude-opus-5-5-1) on a Foundry resource."""

    def __init__(self, judge_name, base_url, deployment_name, api_key, token_provider, parallel_calls):
        # Sign-in: judges.py gives either an API key or an Entra ID token provider; the other one is None.
        self.judge_name = judge_name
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
        """Send the prompt to Claude: the filled-in answer when DeepEval gives a schema, else plain text."""
        judge_ledger.check_budget()
        messages = [{"role": "user", "content": prompt}]

        if schema is not None:
            response = self.client.messages.parse(
                model=self.deployment_name,
                max_tokens=MAX_ANSWER_TOKENS,
                messages=messages,
                output_format=schema,
            )
            count_call(self.judge_name, prompt, response, response.parsed_output)
            return filled_in_answer(response.parsed_output)

        response = self.client.messages.create(
            model=self.deployment_name,
            max_tokens=MAX_ANSWER_TOKENS,
            messages=messages,
        )
        answer = join_text(response)
        count_call(self.judge_name, prompt, response, answer)
        return answer

    async def a_generate(self, prompt, schema=None):
        """Same as generate(), but does not block, so a few calls can run together."""
        judge_ledger.check_budget()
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
                count_call(self.judge_name, prompt, response, response.parsed_output)
                return filled_in_answer(response.parsed_output)

            response = await self.async_client.messages.create(
                model=self.deployment_name,
                max_tokens=MAX_ANSWER_TOKENS,
                messages=messages,
            )
            answer = join_text(response)
            count_call(self.judge_name, prompt, response, answer)
            return answer

    def get_model_name(self):
        return self.deployment_name
