"""Our own DeepEval metrics: Answer quality, Meaning match, Language and Custom labels (the built-in
evaluation's judged methods), and Tool use (the proof of concept's ExpectedToolsMetric, a plain check with no
judge).

A judged metric sends the judge a form to fill in (a pydantic model, like LabelForm below), so every part of a
result comes back with its own reason. DeepEval copies a metric by calling __init__ with the attributes of the
same names, so each class keeps every argument under its own name (model is our judge). DeepEval may also pass
extra settings to measure() in *args and **kwargs; these metrics don't need them.
Import this module only after settings.quiet_deepeval(), because it imports DeepEval.
"""

from deepeval.metrics import BaseConversationalMetric, BaseMetric
from pydantic import BaseModel

# The judge's question for Answer quality, word for word. The criteria are the built-in method's, as Microsoft
# describes them.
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

# The judge's question for Meaning match, word for word, before the question and the two answers.
MEANING_MATCH = """You compare a chatbot's answer with the expected answer, the way Copilot Studio's Meaning
match method does. Judge the meaning, not the wording: do both say the same things? Give a score from 0 (a
different meaning) to 100 (the same meaning), say whether the chatbot's answer is written in the same language
as the expected answer, and give a short reason.
"""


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


class AnswerQualityMetric(BaseConversationalMetric):
    """The share of the four criteria (relevance, groundedness, completeness, abstention) the answers meet."""

    def __init__(self, model, threshold):
        self.model = model
        self.threshold = threshold
        self.include_reason = True
        self.async_mode = False
        self.evaluation_model = model.get_model_name()

    def measure(self, test_case, *args, **kwargs):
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

        # Step 3: the score is the share met (0, 0.25, 0.5, 0.75 or 1). It passes at the threshold.
        self.score = met / 4
        self.success = self.score >= self.threshold
        self.reason = str(met) + " of 4 criteria met. " + " ".join(parts)
        return self.score

    async def a_measure(self, test_case, *args, **kwargs):
        return self.measure(test_case)

    # DeepEval reads the metric's name from __name__. Its base class makes that a property, so this is the
    # one decorator we need (in every class here).
    @property
    def __name__(self):
        return "Answer quality"


class MeaningMatchMetric(BaseMetric):
    """How alike in meaning the chatbot's last answer and the case's expected answer are, from 0 to 1."""

    def __init__(self, expected_answer, model, threshold):
        self.expected_answer = expected_answer
        self.model = model
        self.threshold = threshold
        self.include_reason = True
        self.async_mode = False
        self.evaluation_model = model.get_model_name()

    def measure(self, test_case, *args, **kwargs):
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

    @property
    def __name__(self):
        return "Meaning match"


class LanguageMetric(BaseMetric):
    """1 (pass) when the chatbot's last answer is written in the expected language, else 0 (fail)."""

    def __init__(self, language, model):
        self.language = language
        self.model = model
        self.threshold = 1
        self.include_reason = True
        self.async_mode = False
        self.evaluation_model = model.get_model_name()

    def measure(self, test_case, *args, **kwargs):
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

    @property
    def __name__(self):
        return "Language"


class LabelsMetric(BaseConversationalMetric):
    """Custom labels: 1 (pass) when the label the judge puts on the chat is marked pass, else 0 (fail)."""

    def __init__(self, name, rubric, model):
        self.name = rubric.get("name", name)
        self.rubric = rubric
        self.model = model
        self.threshold = 1
        self.include_reason = True
        self.async_mode = False
        self.evaluation_model = model.get_model_name()

    def measure(self, test_case, *args, **kwargs):
        # Step 1: the judge reads the rubric's instructions and labels, then the chat, and chooses one label.
        question = self.rubric["instructions"].strip() + "\n\nChoose the one label below that fits the "
        question = question + "chatbot's answers best, and give a short reason.\n\nLabels:\n"
        for label in self.rubric["labels"]:
            question = question + "- " + label["name"] + ": " + label.get("description", "") + "\n"
        question = question + "\nThe chat:\n" + chat_text(test_case)
        form = ask_judge(self.model, question, LabelForm)

        # Step 2: find that label. A label that is not in the list is the judge's mistake, so it is an error.
        chosen = None
        names = []
        for label in self.rubric["labels"]:
            names.append(label["name"])
            if label["name"].lower() == form.label.strip().lower():
                chosen = label
        if chosen is None:
            raise ValueError("The judge chose '" + form.label + "', which is not one of: " + ", ".join(names))

        # Step 3: pass when the label is marked pass.
        self.score = 0
        result = "fail"
        if chosen["pass"]:
            self.score = 1
            result = "pass"
        self.success = chosen["pass"]
        self.reason = "Label: " + chosen["name"] + " (" + result + "). " + form.reason
        return self.score

    async def a_measure(self, test_case, *args, **kwargs):
        return self.measure(test_case)

    @property
    def __name__(self):
        return self.name


def tools_used(test_case):
    """Every topic or tool the agent started in a chat, by full name (like agent.topic.StartQuiz)."""
    used = []
    for turn in test_case.turns:
        if turn.tools_called:
            for tool in turn.tools_called:
                used.append(tool.name)
    return used


def is_used(name, used):
    """True when a tool with this full name, or this short name (the part after the last dot), was used."""
    for full_name in used:
        if name == full_name or name == full_name.split(".")[-1]:
            return True
    return False


class ExpectedToolsMetric(BaseConversationalMetric):
    """Tool use: 1 (pass) if the agent started all (or any) of the expected topics or tools, else 0 (fail)."""

    # A topic counts as started when its name is in tools_called on any agent turn. The agent only reports
    # the topics its AI starts, so steps inside a topic (like saving a result) are not seen.

    def __init__(self, expected_tools, match, threshold):
        if match != "all" and match != "any":
            raise ValueError("match must be all or any, not " + str(match))
        self.expected_tools = expected_tools
        self.match = match
        self.threshold = threshold
        self.include_reason = True
        self.async_mode = False
        self.evaluation_model = "None (plain check, no AI judge)"

    def measure(self, test_case, *args, **kwargs):
        # Step 1: list every topic or tool the agent started in this chat.
        used = tools_used(test_case)

        # Step 2: count how many of the expected ones were started.
        found = 0
        for name in self.expected_tools:
            if is_used(name, used):
                found = found + 1

        # Step 3: pass or fail. "all" needs every expected one, "any" needs at least one.
        passed = False
        if self.match == "all" and found == len(self.expected_tools):
            passed = True
        if self.match == "any" and found > 0:
            passed = True
        if len(self.expected_tools) == 0:
            passed = False

        # Step 4: save the score and a one-line reason.
        self.success = passed
        self.score = 0
        if passed:
            self.score = 1
        expected = "Expected (" + self.match + "): " + ", ".join(self.expected_tools) + ". Used: "
        if len(self.expected_tools) == 0:
            self.reason = "Invalid: this case has no tools_all or tools_any."
        elif len(used) == 0:
            self.reason = expected + "none."
        else:
            self.reason = expected + ", ".join(used) + "."
        return self.score

    async def a_measure(self, test_case, *args, **kwargs):
        return self.measure(test_case)

    @property
    def __name__(self):
        return "Tool use"
