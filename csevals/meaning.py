"""Meaning match and Language, like the built-in evaluation: our judge reads the chatbot's last answer.

Meaning match compares it with the case's expected_answer, from 0 to 100 (it passes at 50 unless the rubric's
pass_score or the case's meaning_match_min says otherwise). As in the built-in method, a case without an
expected answer is invalid, and an answer in another language does not match. Language checks that the answer
is written in the case's expect_language. Import this module only after settings.quiet_deepeval().
"""

from deepeval.metrics import BaseMetric

from csevals.judge_forms import LanguageForm, MeaningForm, ask_judge

# The judge's question, word for word, before the question, the expected answer and the chatbot's answer.
MEANING_MATCH = """You compare a chatbot's answer with the expected answer, the way Copilot Studio's Meaning
match method does. Judge the meaning, not the wording: do both say the same things? Give a score from 0 (a
different meaning) to 100 (the same meaning), say whether the chatbot's answer is written in the same language
as the expected answer, and give a short reason.
"""


class MeaningMatchMetric(BaseMetric):
    """How alike in meaning the chatbot's last answer and the case's expected answer are, from 0 to 1."""

    def __init__(self, expected_answer, model, threshold):
        # DeepEval copies a metric by calling __init__ with the attributes of the same names,
        # so each argument is kept under its own name (model is our judge).
        self.expected_answer = expected_answer
        self.model = model
        self.threshold = threshold
        self.include_reason = True
        self.async_mode = False
        self.evaluation_model = model.get_model_name()

    def measure(self, test_case, *args, **kwargs):
        # DeepEval may pass extra settings in *args and **kwargs. This metric does not need them.
        if self.expected_answer == "":
            # Not sent to the judge. A reason starting with "Invalid:" makes the result invalid (scoring.py).
            self.score = 0
            self.reason = "Invalid: this case has no expected_answer."
            return self.score

        question = MEANING_MATCH + "\nQuestion: " + test_case.input
        question = question + "\nExpected answer: " + self.expected_answer
        question = question + "\nChatbot's answer: " + test_case.actual_output
        form = ask_judge(self.model, question, MeaningForm)
        score = form.score
        if score < 0:
            score = 0
        if score > 100:
            score = 100
        if form.same_language:
            self.score = score / 100
            self.reason = "Meaning " + str(score) + " out of 100. " + form.reason
        else:
            # As in the built-in method, an answer in another language does not match.
            self.score = 0
            self.reason = "The answer is in another language than the expected answer. " + form.reason
        self.success = self.score >= self.threshold
        return self.score

    async def a_measure(self, test_case, *args, **kwargs):
        return self.measure(test_case)

    # DeepEval reads the metric's name from __name__, a property in its base class.
    @property
    def __name__(self):
        return "Meaning match"


class LanguageMetric(BaseMetric):
    """1 (pass) when the chatbot's last answer is written in the expected language, else 0 (fail)."""

    def __init__(self, language, model):
        # As above: DeepEval copies a metric with the attributes named like the arguments.
        self.language = language
        self.model = model
        self.threshold = 1
        self.include_reason = True
        self.async_mode = False
        self.evaluation_model = model.get_model_name()

    def measure(self, test_case, *args, **kwargs):
        # DeepEval may pass extra settings in *args and **kwargs. This metric does not need them.
        question = "Say which language the chatbot's answer below is written in, whether that is "
        question = question + self.language + ", and give a short reason.\n\n"
        question = question + "Answer: " + test_case.actual_output
        form = ask_judge(self.model, question, LanguageForm)
        self.score = 0
        if form.matches:
            self.score = 1
        self.success = form.matches
        self.reason = "Expected " + self.language + ". Found " + form.language + ". " + form.reason
        return self.score

    async def a_measure(self, test_case, *args, **kwargs):
        return self.measure(test_case)

    # DeepEval reads the metric's name from __name__, a property in its base class.
    @property
    def __name__(self):
        return "Language"
