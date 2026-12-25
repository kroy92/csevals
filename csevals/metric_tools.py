"""The Tool use metric: the proof of concept's ExpectedToolsMetric, like Copilot Studio's Tool use method."""

from deepeval.metrics import BaseConversationalMetric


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
    """Score 1 (pass) if the agent started all (or any) of the expected topics or tools, else 0 (fail)."""

    # A topic counts as started when its name is in tools_called on any agent turn. The agent only
    # reports the topics its AI starts, so steps inside a topic (like saving a result) are not seen.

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
        # DeepEval may pass extra settings in *args and **kwargs. This check does not need them.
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

    # DeepEval reads the metric's name from __name__. Its base class makes that a property,
    # so this is the one decorator we need.
    @property
    def __name__(self):
        return "Tool use"
