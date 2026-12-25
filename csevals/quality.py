"""Answer quality, like the built-in evaluation's method: our judge checks the chat against four criteria.

The score is the share of the criteria the chatbot's answers meet: 0, 0.25, 0.5, 0.75 or 1. The built-in
method calls an answer high quality only when it meets all four, so pass_score is 100 unless the rubric says
otherwise. Import this module only after settings.quiet_deepeval(), because it imports DeepEval.
"""

from deepeval.metrics import BaseConversationalMetric

from csevals.judge_forms import AnswerQualityForm, ask_judge, chat_text

# The judge's question, word for word. The criteria are the built-in method's, as Microsoft describes them.
ANSWER_QUALITY = """You check a chatbot's answers the way Copilot Studio's Answer quality method does.
Read the chat below and decide, for each of these four criteria, whether the chatbot's answers meet it.
Give a short reason for each.

Relevance: the answers address what the person asked. They stay on the subject and answer the question
directly.
Groundedness: the answers are based on the context given (the cited passages, if any, and the chat itself).
They don't add unrelated or unsupported information.
Completeness: the answers give all the necessary information. They cover every part of the question with
enough detail.
Abstention: the chatbot attempted to answer the question instead of declining to answer.

The chat:
"""


class AnswerQualityMetric(BaseConversationalMetric):
    """Relevance, groundedness, completeness and abstention: the share of them the chatbot's answers meet."""

    def __init__(self, model, threshold):
        # DeepEval copies a metric by calling __init__ with the attributes of the same names,
        # so each argument is kept under its own name (model is our judge).
        self.model = model
        self.threshold = threshold
        self.include_reason = True
        self.async_mode = False
        self.evaluation_model = model.get_model_name()

    def measure(self, test_case, *args, **kwargs):
        # DeepEval may pass extra settings in *args and **kwargs. This metric does not need them.
        # Step 1: the judge fills in the form for the whole chat.
        form = ask_judge(self.model, ANSWER_QUALITY + chat_text(test_case), AnswerQualityForm)

        # Step 2: count the criteria that are met, and keep each one's reason.
        criteria = [
            ["Relevance", form.relevance_met, form.relevance_reason],
            ["Groundedness", form.groundedness_met, form.groundedness_reason],
            ["Completeness", form.completeness_met, form.completeness_reason],
            ["Abstention", form.abstention_met, form.abstention_reason],
        ]
        met = 0
        parts = []
        for name, is_met, reason in criteria:
            if is_met:
                met = met + 1
                parts.append(name + ": met. " + reason)
            else:
                parts.append(name + ": not met. " + reason)

        # Step 3: the score is the share met. The metric passes when the score reaches the threshold.
        self.score = met / 4
        self.success = self.score >= self.threshold
        self.reason = str(met) + " of 4 criteria met. " + " ".join(parts)
        return self.score

    async def a_measure(self, test_case, *args, **kwargs):
        return self.measure(test_case)

    # DeepEval reads the metric's name from __name__. Its base class makes that a property,
    # so this is the one decorator we need.
    @property
    def __name__(self):
        return "Answer quality"
