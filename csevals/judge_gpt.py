"""GPT as a judge on Azure AI Foundry: the proof of concept's FoundryGPT, plus the ledger."""

import asyncio

from deepeval.models import DeepEvalBaseLLM
from openai import AsyncOpenAI, OpenAI

from csevals import judge_ledger
from csevals.judge_claude import MAX_RETRIES, filled_in_answer


def count_call(judge_name, prompt, response, answer):
    """Put one call in the ledger. The response's usage gives the tokens, and how many went on reasoning."""
    input_tokens = 0
    output_tokens = 0
    reasoning_tokens = 0
    usage = response.usage
    if usage is not None:
        input_tokens = usage.input_tokens
        output_tokens = usage.output_tokens
        if usage.output_tokens_details is not None:
            reasoning_tokens = usage.output_tokens_details.reasoning_tokens
    judge_ledger.add_usage(judge_name, input_tokens, output_tokens, reasoning_tokens)
    judge_ledger.save_call(judge_name, prompt, answer)


class FoundryGPT(DeepEvalBaseLLM):
    """A GPT judge (for example gpt-6.2-astra) on a Foundry resource."""

    def __init__(
        self, judge_name, base_url, deployment_name, reasoning_effort, api_key, token_provider, calls
    ):
        self.judge_name = judge_name
        self.deployment_name = deployment_name
        self.reasoning_effort = reasoning_effort
        self.parallel_calls = calls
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
        self.call_limit = asyncio.Semaphore(calls)
        super().__init__(deployment_name)

    def load_model(self):
        return self.client

    def generate(self, prompt, schema=None):
        """Send the prompt to GPT: the filled-in answer when DeepEval gives a schema, else plain text."""
        judge_ledger.check_budget()
        if schema is not None:
            response = self.client.responses.parse(
                model=self.deployment_name,
                input=prompt,
                reasoning={"effort": self.reasoning_effort},
                text_format=schema,
            )
            count_call(self.judge_name, prompt, response, response.output_parsed)
            return filled_in_answer(response.output_parsed)

        response = self.client.responses.create(
            model=self.deployment_name,
            input=prompt,
            reasoning={"effort": self.reasoning_effort},
        )
        count_call(self.judge_name, prompt, response, response.output_text)
        return response.output_text

    async def a_generate(self, prompt, schema=None):
        """Same as generate(), but does not block, so a few calls can run together."""
        judge_ledger.check_budget()
        # Wait here until fewer than parallel_calls calls are running.
        async with self.call_limit:
            if schema is not None:
                response = await self.async_client.responses.parse(
                    model=self.deployment_name,
                    input=prompt,
                    reasoning={"effort": self.reasoning_effort},
                    text_format=schema,
                )
                count_call(self.judge_name, prompt, response, response.output_parsed)
                return filled_in_answer(response.output_parsed)

            response = await self.async_client.responses.create(
                model=self.deployment_name,
                input=prompt,
                reasoning={"effort": self.reasoning_effort},
            )
            count_call(self.judge_name, prompt, response, response.output_text)
            return response.output_text

    def get_model_name(self):
        return self.deployment_name + " (reasoning: " + self.reasoning_effort + ")"
