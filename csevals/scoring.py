"""Scoring: a chat's judged metrics, saved with its recording, or from DeepEval with our judge.

Without a judge (an offline run), only the metrics that need none (like Tool use) are scored.
Import this module only after settings.quiet_deepeval(), because it imports DeepEval.
"""

import copy

from deepeval import evaluate
from deepeval.evaluate import CacheConfig, DisplayConfig, ErrorConfig

from csevals import deepeval_case, metrics, trace_tools

# DeepEval prints every chat it scores. The report shows the results instead, so chat text stays out of logs.
QUIET = DisplayConfig(print_results=False, show_indicator=False)
# A metric that breaks (for example the judge did not answer) is reported as an error; the others still run.
KEEP_GOING = ErrorConfig(ignore_errors=True)
# DeepEval keeps single-answer results in cache files. A new process that finds them needs a shared Windows
# file lock to read them, which needs pywin32 (not installed), and then stops. csevals never uses that cache,
# so it is not written.
NO_CACHE = CacheConfig(write_cache=False)


def score_chat(agent, case, chat, judge):
    """The case's metric results: the ones saved with its recording, else DeepEval's (with our judge)."""
    if chat.get("judged") is not None:
        return copy.deepcopy(chat["judged"])
    names = metrics.metric_names(case, agent)
    if judge is None:
        names = no_judge_names(names, agent)
    if len(names) == 0:
        return []

    made = metrics.make_metrics(names, agent, case, judge, trace_tools.available_tools_of(chat["turns"]))
    test_case = deepeval_case.conversation_case(case, agent, chat["turns"])
    scored = []
    if len(made["conversation"]) > 0:
        scored = scored + run_deepeval(test_case, made["conversation"])
    if len(made["answer"]) > 0:
        scored = scored + run_deepeval(deepeval_case.answer_case(test_case), made["answer"])
    return scored


def no_judge_names(names, agent):
    """The metrics in names that need no judge (kind "tool_use")."""
    found = []
    for name in names:
        if agent["rubrics"]["metric"][name]["kind"] == "tool_use":
            found.append(name)
    return found


def run_deepeval(test_case, metric_list):
    """One DeepEval evaluate() call: each metric's name, score, threshold, passed, reason, judge and error."""
    outcome = evaluate(
        [test_case], metric_list, display_config=QUIET, error_config=KEEP_GOING, cache_config=NO_CACHE
    )
    scored = []
    for data in outcome.test_results[0].metrics_data:
        result = {"name": data.name, "score": data.score, "threshold": data.threshold}
        result["passed"] = bool(data.success)
        result["reason"] = data.reason or ""
        # DeepEval's copy of a conversation rubric names its judge twice, like "gpt (audio: gpt)"; it is one.
        result["judge"] = (data.evaluation_model or "").split(" (audio: ")[0]
        result["error"] = data.error
        # A metric that lacks what it needs (like Meaning match without an expected answer) starts its reason
        # with "Invalid:". As in the built-in evaluation, that result is invalid: it has no score and does not
        # fail the case.
        result["invalid"] = result["reason"].startswith("Invalid:")
        if result["invalid"]:
            result["score"] = None
            result["passed"] = True
        scored.append(result)
    return scored
