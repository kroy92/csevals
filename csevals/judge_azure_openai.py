"""DeepEval's own Azure OpenAI judge, signed in with Entra ID (no key needed), counted in the ledger."""

import asyncio

from deepeval.models import AzureOpenAIModel

from csevals import judge_ledger


class AzureOpenAIJudge(AzureOpenAIModel):
    """DeepEval's AzureOpenAIModel that also keeps to its parallel calls, counts tokens and saves calls."""

    def __init__(self, judge_name, base_url, deployment_name, api_version, api_key, token_provider, calls):
        self.judge_name = judge_name
        self.parallel_calls = calls
        self.call_limit = asyncio.Semaphore(calls)
        super().__init__(
            model=deployment_name,
            deployment_name=deployment_name,
            base_url=base_url,
            api_version=api_version,
            api_key=api_key,
            azure_ad_token_provider=token_provider,
        )

    def generate(self, prompt, schema=None):
        """Ask the judge through DeepEval and keep the call. Gives back (answer, cost) like DeepEval."""
        judge_ledger.check_budget()
        answer, cost = super().generate(prompt, schema=schema)
        judge_ledger.save_call(self.judge_name, prompt, answer)
        return answer, cost

    async def a_generate(self, prompt, schema=None):
        """Same as generate(), but does not block, so a few calls can run together."""
        judge_ledger.check_budget()
        # Wait here until fewer than parallel_calls calls are running.
        async with self.call_limit:
            answer, cost = await super().a_generate(prompt, schema=schema)
        judge_ledger.save_call(self.judge_name, prompt, answer)
        return answer, cost

    def calculate_cost(self, input_tokens, output_tokens, audio_input_tokens=0):
        """DeepEval calls this after every answer with the tokens it used, so the ledger counts them here."""
        judge_ledger.add_usage(self.judge_name, input_tokens, output_tokens, 0)
        return super().calculate_cost(input_tokens, output_tokens, audio_input_tokens)
