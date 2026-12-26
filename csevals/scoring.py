"""Scoring: a chat's judged metrics, saved with its recording, or from DeepEval with our judge.

The chat is first turned into a DeepEval test case, in the shape the proof of concept gave its judge. Person
turns: the typed text, or "Card submission: <what was done>" with the values sent. Agent turns: one per
message, its text and the JSON of any cards it carried. The tools started in a reply go on the next agent
message, and the citations of a message become that turn's retrieval_context. Without a judge (an offline
run), only the metrics that need none (like Tool use) are scored.
Import this module only after settings.quiet_deepeval(), because it imports DeepEval.
"""

import contextlib
import copy
import io
import json
from pathlib import Path

from deepeval import evaluate
from deepeval.evaluate import CacheConfig, DisplayConfig, ErrorConfig
from deepeval.test_case import ConversationalTestCase, LLMTestCase, ToolCall, Turn

from csevals import metrics, trace_tools
from csevals.project import text_in
from csevals.trace import citations_of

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
    test_case = conversation_case(case, agent, chat["turns"])
    scored = []
    if len(made["conversation"]) > 0:
        scored = scored + run_deepeval(test_case, made["conversation"])
    if len(made["answer"]) > 0:
        scored = scored + run_deepeval(answer_case(test_case), made["answer"])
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
    # After every evaluate() DeepEval also prints its own summary and an advert for its website. Inside this
    # "with", whatever is printed goes into a text buffer that is thrown away (the report has the results).
    with contextlib.redirect_stdout(io.StringIO()):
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


def conversation_case(case, agent, turns):
    """The DeepEval test case for one chat: its turns, the case's plan and files, and the agent's role."""
    return ConversationalTestCase(
        name=text_in(case, "case_id"),
        scenario=filled(text_in(case, "scenario")),
        expected_outcome=filled(text_in(case, "expected_outcome")),
        turns=deepeval_turns(turns),
        metadata=case_files(case, agent),
        chatbot_role=agent["settings"].get("chatbot_role"),
    )


def filled(text):
    """None for empty text, because DeepEval treats a missing value and an empty one differently."""
    if text == "":
        return None
    return text


def case_files(case, agent):
    """The text of each file the case names, by the name agent.toml gives it, like {"transcript": "..."}."""
    files = {}
    columns = agent["settings"].get("case_files", {})
    for name in columns:
        path = text_in(case, columns[name])
        if path != "":
            files[name] = (Path(agent["folder"]) / path).read_text(encoding="utf-8")
    return files


def deepeval_turns(turns):
    """The chat as DeepEval turns: what the person sent, then one agent turn per message."""
    started = tools_started(turns)
    result = []
    waiting_tools = []
    for index in range(len(turns)):
        turn = turns[index]
        sent = user_content(turn)
        if index > 0 and sent != "":
            result.append(Turn(role="user", content=sent))
        for tool in started[index]:
            waiting_tools.append(tool)
        for activity in turn["replies"]:
            content = agent_content(activity)
            if content == "":
                continue
            tools = None
            if len(waiting_tools) > 0:
                tools = waiting_tools
                waiting_tools = []
            cited = passages(citations_of([activity], index))
            if len(cited) == 0:
                cited = None
            agent_turn = Turn(role="assistant", content=content, tools_called=tools, retrieval_context=cited)
            result.append(agent_turn)
    return result


def user_content(turn):
    """What the person sent in a turn, as the judge reads it. Empty for a greeting or a wait."""
    if "sent" not in turn:
        return turn.get("note", "")  # a recording keeps only a note of what was sent
    sent = turn["sent"]
    if sent is None:
        return ""
    if sent.get("type") == "message" and "value" in sent:
        return "Card submission: " + turn["note"] + "\n" + json.dumps(sent["value"], ensure_ascii=False)
    if sent.get("type") == "message":
        return sent.get("text", "")
    return turn["note"]  # an event, a card action or the end of the chat: the note says what it was


def agent_content(activity):
    """An agent message as the judge reads it: its text, then the JSON of each card it carried."""
    if activity.get("type") != "message":
        return ""
    parts = []
    if activity.get("text"):
        parts.append(activity["text"])
    for attachment in activity.get("attachments") or []:
        parts.append(json.dumps(attachment.get("content"), ensure_ascii=False))
    return "\n".join(parts)


def tools_started(turns):
    """The tools started in each turn, as DeepEval ToolCalls: {turn number: [ToolCall, ...]}."""
    started = {}
    for index in range(len(turns)):
        started[index] = []
    for call in trace_tools.tool_calls_of(turns):
        tool = ToolCall(name=call["name"], reasoning=call["thought"], input_parameters=call["arguments"])
        started[call["triggered_turn"]].append(tool)
    return started


def passages(citations):
    """The cited passages: each citation's text, else its abstract, else its name."""
    found = []
    for citation in citations:
        passage = citation["text"]
        if passage == "":
            passage = citation["abstract"]
        if passage == "":
            passage = citation["name"]
        found.append(passage)
    return found


def answer_case(conversation):
    """The last question and its answer, for metrics that score one answer (like citation_faithfulness)."""
    turns = conversation.turns
    last_question = -1
    for index in range(len(turns)):
        if turns[index].role == "user":
            last_question = index
    if last_question == -1:
        raise ValueError("The chat has no question, so there is no answer to score.")
    answer = ""
    context = []
    for turn in turns[last_question + 1 :]:
        answer = answer + turn.content + "\n"
        if turn.retrieval_context:
            context = context + turn.retrieval_context
    question = turns[last_question].content
    return LLMTestCase(input=question, actual_output=answer.strip(), retrieval_context=context)
