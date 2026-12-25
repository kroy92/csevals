"""Custom labels, like the built-in evaluation's Custom method: the judge puts one of the rubric's labels on
the chat, following the rubric's instructions. A label marked pass = true passes; any other label fails.
Import this module only after settings.quiet_deepeval(), because it imports DeepEval.
"""

from deepeval.metrics import BaseConversationalMetric

from csevals.judge_forms import LabelForm, ask_judge, chat_text


class LabelsMetric(BaseConversationalMetric):
    """1 (pass) when the judge's label is marked pass in rubrics.toml, else 0 (fail)."""

    def __init__(self, name, rubric, model):
        # DeepEval copies a metric by calling __init__ with the attributes of the same names,
        # so each argument is kept under its own name (model is our judge).
        self.name = rubric.get("name", name)
        self.rubric = rubric
        self.instructions = rubric["instructions"]
        self.labels = rubric["labels"]
        self.model = model
        self.threshold = 1
        self.include_reason = True
        self.async_mode = False
        self.evaluation_model = model.get_model_name()

    def question(self, test_case):
        """The judge's question: the rubric's instructions, the labels to choose from, then the chat."""
        text = self.instructions.strip() + "\n\nChoose the one label below that fits the chatbot's answers "
        text = text + "best, and give a short reason.\n\nLabels:\n"
        for label in self.labels:
            text = text + "- " + label["name"] + ": " + label.get("description", "") + "\n"
        return text + "\nThe chat:\n" + chat_text(test_case)

    def measure(self, test_case, *args, **kwargs):
        # DeepEval may pass extra settings in *args and **kwargs. This metric does not need them.
        # Step 1: the judge chooses one label for the chat.
        form = ask_judge(self.model, self.question(test_case), LabelForm)

        # Step 2: find that label. A label that is not in the list is the judge's mistake, so it is an error.
        chosen = None
        names = []
        for label in self.labels:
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

    # DeepEval reads the metric's name from __name__, a property in its base class.
    @property
    def __name__(self):
        return self.name
