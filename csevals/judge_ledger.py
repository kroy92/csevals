"""The judge ledger: calls and tokens per judge, the run's token budget, and the saved judge calls.

Each test worker (pytest -n) is a separate process with its own ledger, so each worker gets an equal share
of the run's token budget and of each judge's parallel calls. The runner adds the workers' ledgers up.
"""

import json
import os
from pathlib import Path

from csevals import masking

# Calls and tokens per judge, like {"sol": {"calls": 2, "input_tokens": 9000, "output_tokens": 800, ...}}.
USAGE = {}
# This worker's share of the token budget (None: no budget), where to save the calls (None: don't save),
# and how many calls were saved so far.
RUN = {"max_tokens": None, "calls_folder": None, "saved": 0}
# The words a judge error starts with when the budget stops it (triage.py looks for them).
BUDGET_USED_UP = "The judge token budget is used up"


def start(max_tokens_per_run, calls_folder):
    """Start a new ledger for a run."""
    USAGE.clear()
    RUN["max_tokens"] = None
    if max_tokens_per_run is not None:
        RUN["max_tokens"] = max_tokens_per_run // worker_count()
    RUN["calls_folder"] = calls_folder
    RUN["saved"] = 0


def worker_count():
    """How many test workers share the run. pytest -n sets PYTEST_XDIST_WORKER_COUNT; without -n it is 1."""
    return int(os.environ.get("PYTEST_XDIST_WORKER_COUNT", "1"))


def calls_per_worker(parallel_calls):
    """This worker's share of a judge's parallel calls (at least 1), so all workers keep the limit."""
    share = parallel_calls // worker_count()
    if share < 1:
        share = 1
    return share


def tokens_used():
    """All the tokens this worker's judges have used so far (reasoning tokens are part of the output)."""
    total = 0
    for name in USAGE:
        total = total + USAGE[name]["input_tokens"] + USAGE[name]["output_tokens"]
    return total


def check_budget():
    """Stop before a judge call when this worker has used up its share of the token budget."""
    limit = RUN["max_tokens"]
    if limit is not None and tokens_used() >= limit:
        used = str(tokens_used()) + " of " + str(limit) + " tokens"
        raise RuntimeError(BUDGET_USED_UP + ": " + used + " for this worker.")


def add_usage(judge_name, input_tokens, output_tokens, reasoning_tokens):
    """Count one judge call and the tokens it used."""
    if judge_name not in USAGE:
        USAGE[judge_name] = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0}
    usage = USAGE[judge_name]
    usage["calls"] = usage["calls"] + 1
    usage["input_tokens"] = usage["input_tokens"] + input_tokens
    usage["output_tokens"] = usage["output_tokens"] + output_tokens
    usage["reasoning_tokens"] = usage["reasoning_tokens"] + reasoning_tokens


def save_call(judge_name, prompt, answer):
    """Save one judge call, its question and its answer (both masked), when the run keeps them."""
    if RUN["calls_folder"] is None:
        return
    RUN["saved"] = RUN["saved"] + 1
    # Each worker numbers its own calls, so the worker's name (like gw0) keeps the file names apart.
    worker = os.environ.get("PYTEST_XDIST_WORKER", "main")
    path = Path(RUN["calls_folder"]) / (worker + "-call-" + str(RUN["saved"]) + ".json")
    call = {
        "judge": judge_name,
        "question": masking.mask_text(str(prompt)),
        "answer": masking.mask_text(answer_text(answer)),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(call, indent=2, ensure_ascii=False), encoding="utf-8")


def answer_text(answer):
    """A judge's answer as text: a filled-in form (a pydantic model, like score and reason) becomes JSON."""
    if hasattr(answer, "model_dump_json"):
        return answer.model_dump_json()
    return str(answer)
