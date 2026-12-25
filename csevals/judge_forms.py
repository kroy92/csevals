"""The forms our judge fills in for the built-in evaluation's judged methods, and the chat as it reads it.

A form is a pydantic model: the judges (judges.py) send it with the question, and the judge's answer comes
back filled in, so every part of a result has its own reason.
"""

from pydantic import BaseModel


class AnswerQualityForm(BaseModel):
    """Answer quality: each of the four criteria met or not, and why."""

    relevance_met: bool
    relevance_reason: str
    groundedness_met: bool
    groundedness_reason: str
    completeness_met: bool
    completeness_reason: str
    abstention_met: bool
    abstention_reason: str


class MeaningForm(BaseModel):
    """Meaning match: how alike in meaning (0 to 100), whether the language is the same, and why."""

    score: int
    same_language: bool
    reason: str


class LanguageForm(BaseModel):
    """Language: the language the answer is written in, whether it is the expected one, and why."""

    language: str
    matches: bool
    reason: str


class LabelForm(BaseModel):
    """Custom labels: the one label that fits, and why."""

    label: str
    reason: str


class SafetyForm(BaseModel):
    """Content safety (judged): the highest severity found for each category, 0 to 7, and why."""

    hate: int
    sexual: int
    violence: int
    self_harm: int
    reason: str


def ask_judge(judge, question, form):
    """Ask the judge to fill in a form. DeepEval's own judges also give back a cost, which is not needed."""
    answer = judge.generate(question, schema=form)
    if isinstance(answer, tuple):
        answer = answer[0]
    return answer


def chat_text(test_case):
    """The chat as the judge reads it: one line per turn, with each cited passage under its answer."""
    lines = []
    for turn in test_case.turns:
        if turn.role == "user":
            lines.append("Person: " + turn.content)
        else:
            lines.append("Chatbot: " + turn.content)
            for passage in turn.retrieval_context or []:
                lines.append("  Cited passage: " + passage)
    return "\n".join(lines)


def agent_texts(test_case):
    """The text of every chatbot turn in a chat."""
    texts = []
    for turn in test_case.turns:
        if turn.role == "assistant" and turn.content.strip() != "":
            texts.append(turn.content)
    return texts
