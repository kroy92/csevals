"""Turn a chat into DeepEval test cases, in the shape the proof of concept gave its judge.

Person turns: the typed text, or "Card submission: <what was done>" with the values sent. Agent turns: one per
message, its text and the JSON of any cards it carried. The tools started in a reply go on the next agent
message, and the citations of a message become that turn's retrieval_context.
Import this module only after settings.quiet_deepeval(), because it imports DeepEval.
"""

import json
from pathlib import Path

from deepeval.test_case import ConversationalTestCase, LLMTestCase, ToolCall, Turn

from csevals.trace_features import citations_of
from csevals.trace_tools import tool_calls_of
from csevals.validate_cases import text_in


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
    for call in tool_calls_of(turns):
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
