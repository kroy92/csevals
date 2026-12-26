"""Stand-ins for the judges' clients, so the judge tests never call a model. Each one remembers its calls."""

from pathlib import Path
from types import SimpleNamespace

import requests
from pydantic import BaseModel
from run_helpers import QUIZ_VALUES

from csevals import judges, preflight, project, scoring

EXAMPLE = project.load_project(Path(__file__).resolve().parent.parent / "examples" / "quiz")["settings"]
# Where the preflight asks the quiz example's judge for its list of models.
MODELS = QUIZ_VALUES["JUDGE_FOUNDRY_URL"] + "/openai/v1/models"

SCORE = {"name": "Dynamic quiz conversation [Conversational GEval]", "score": 1.0, "threshold": 0.75}
SCORE["passed"] = True
SCORE["reason"] = "The quiz went as planned."
SCORE["judge"] = "made-up judge"
SCORE["error"] = None
SCORE["invalid"] = False


class EvaluationResult(BaseModel):
    """The shape DeepEval asks a judge to fill in (as in the proof of concept's tests)."""

    reason: str
    score: float


def judge_named(name, monkeypatch, workers=1):
    """One of the example project's judges (claude, sonnet, astra or sol), with a made-up Foundry address,
    for a run with this many workers."""
    monkeypatch.setenv("JUDGE_FOUNDRY_URL", "https://res.services.ai.azure.com")
    chosen = dict(EXAMPLE)
    chosen["judge"] = {"name": name}
    return judges.make_judge(chosen, workers)


def usage(input_tokens, output_tokens, reasoning_tokens):
    """Token counts, in the shape Claude's and GPT's answers carry them."""
    details = SimpleNamespace(reasoning_tokens=reasoning_tokens)
    return SimpleNamespace(
        input_tokens=input_tokens, output_tokens=output_tokens, output_tokens_details=details
    )


def claude_answer(text, parsed):
    """What Claude gives back (text for create, parsed for parse): 100 tokens in, 20 out."""
    content = [SimpleNamespace(type="text", text=text)]
    return SimpleNamespace(content=content, parsed_output=parsed, usage=usage(100, 20, 0))


def gpt_answer(text, parsed):
    """What GPT gives back (text for create, parsed for parse): 300 tokens in, 50 out (30 reasoning)."""
    return SimpleNamespace(output_text=text, output_parsed=parsed, usage=usage(300, 50, 30))


def fake_clients(answer):
    """A client and an async client whose create and parse calls all give back answer."""
    calls = []

    # kwargs holds the named arguments the judge sent, like model=... and messages=...
    def call(**kwargs):
        calls.append(kwargs)
        return answer

    async def async_call(**kwargs):
        return call(**kwargs)

    sync_calls = SimpleNamespace(create=call, parse=call)
    async_calls = SimpleNamespace(create=async_call, parse=async_call)
    client = SimpleNamespace(messages=sync_calls, responses=sync_calls, calls=calls)
    async_client = SimpleNamespace(messages=async_calls, responses=async_calls, calls=calls)
    return client, async_client


def form_filling_clients(fields):
    """A GPT client and async client that fill in the form a judge sends (text_format) with fields, as the
    real service does. DeepEval checks that it gets its own form back. Each call uses 350 tokens."""

    def parse(**kwargs):
        return gpt_answer("", kwargs["text_format"](**fields))

    async def async_parse(**kwargs):
        return parse(**kwargs)

    client = SimpleNamespace(responses=SimpleNamespace(parse=parse))
    async_client = SimpleNamespace(responses=SimpleNamespace(parse=async_parse))
    return client, async_client


def failing_clients(error):
    """A client and an async client whose every call fails with error, as when the judge's service is down."""

    def call(**kwargs):
        raise error

    async def async_call(**kwargs):
        raise error

    sync_calls = SimpleNamespace(create=call, parse=call)
    async_calls = SimpleNamespace(create=async_call, parse=async_call)
    client = SimpleNamespace(messages=sync_calls, responses=sync_calls)
    async_client = SimpleNamespace(messages=async_calls, responses=async_calls)
    return client, async_client


def azure_client(content):
    """A stand-in for DeepEval's Azure OpenAI client: each answer is content, 400 tokens in, 60 out."""
    calls = []

    def call(**kwargs):
        calls.append(kwargs)
        message = SimpleNamespace(content=content, parsed=None)
        counts = SimpleNamespace(prompt_tokens=400, completion_tokens=60)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=counts)

    chat = SimpleNamespace(completions=SimpleNamespace(create=call, parse=call))
    return SimpleNamespace(chat=chat, beta=SimpleNamespace(chat=chat), calls=calls)


def form_judge(answer):
    """A judge that fills in any form with answer (a dictionary) and remembers every question it was asked."""
    questions = []

    def generate(question, schema=None):
        questions.append(question)
        return schema(**answer)  # the form, built from the dictionary's names and values

    def get_model_name():
        return "fake judge"

    return SimpleNamespace(generate=generate, get_model_name=get_model_name, questions=questions)


def azure_judge(monkeypatch, client):
    """DeepEval's Azure OpenAI judge from a made-up project, talking to client instead of Azure."""
    monkeypatch.setenv("AZURE_JUDGE_URL", "https://res.openai.azure.com")
    table = {"provider": "azure_openai", "url": "env:AZURE_JUDGE_URL", "deployment": "gpt-judge"}
    table["api_version"] = "2024-10-21"
    judge = judges.make_judge({"judge": {"name": "az"}, "judges": {"az": table}}, 1)

    # DeepEval asks load_model() for its client before every call.
    def fake_load_model(async_mode=False):
        return client

    judge.load_model = fake_load_model
    return judge


def fake_judging(monkeypatch):
    """Score every chat with SCORE instead of asking the judge. Gives back the judges it was given."""
    judges_given = []

    def score_chat(agent, case, chat, judge):
        judges_given.append(judge)
        return [dict(SCORE)]

    monkeypatch.setattr(scoring, "score_chat", score_chat)
    return judges_given


def fake_judge_service(monkeypatch, status, text):
    """The judge's service answers the preflight's request for its models with this status and text, or
    can't be reached when status is None. Gives back the requests it got, as [address, headers]."""
    asked = []

    def get(url, headers, timeout):
        asked.append([url, headers])
        if status is None:
            raise requests.ConnectionError("made-up: the network is down")
        return SimpleNamespace(status_code=status, text=text)

    fake_requests = SimpleNamespace(get=get, RequestException=requests.RequestException)
    monkeypatch.setattr(preflight, "requests", fake_requests)
    return asked
