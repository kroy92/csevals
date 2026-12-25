"""Build a case's DeepEval metrics from the agent's rubrics.toml. Every judged metric gets our judge.

Kinds: "geval" (a rubric written out in rubrics.toml), "builtin" (a DeepEval library metric, by name),
"tool_use" (the proof of concept's Tool use check, no judge), and the built-in evaluation's methods
"answer_quality", "meaning_match", "labels" and "content_safety". A case's expect_language adds Language.
Import this module only after settings.quiet_deepeval(), because it imports DeepEval.
"""

from deepeval.metrics import (
    ConversationalGEval,
    ConversationCompletenessMetric,
    GoalAccuracyMetric,
    KnowledgeRetentionMetric,
    RoleAdherenceMetric,
    ToolUseMetric,
    TopicAdherenceMetric,
    TurnContextualRelevancyMetric,
    TurnFaithfulnessMetric,
    TurnRelevancyMetric,
)
from deepeval.metrics.community import CitationFaithfulnessMetric
from deepeval.test_case import MultiTurnParams, ToolCall

from csevals.labels import LabelsMetric
from csevals.meaning import LanguageMetric, MeaningMatchMetric
from csevals.metric_tools import ExpectedToolsMetric
from csevals.quality import AnswerQualityMetric
from csevals.safety import ContentSafetyMetric
from csevals.validate_cases import split_list, text_in

# DeepEval's own metrics that need nothing but the judge, by the name a rubric gives them.
LIBRARY_METRICS = {
    "turn_relevancy": TurnRelevancyMetric,
    "conversation_completeness": ConversationCompletenessMetric,
    "knowledge_retention": KnowledgeRetentionMetric,
    "role_adherence": RoleAdherenceMetric,
    "goal_accuracy": GoalAccuracyMetric,
    "turn_faithfulness": TurnFaithfulnessMetric,
    "turn_contextual_relevancy": TurnContextualRelevancyMetric,
}


def metric_names(case, agent):
    """The metrics a case is scored with: its metrics column, else the agent's defaults. "none" means none."""
    names = split_list(text_in(case, "metrics"))
    if len(names) == 0:
        names = agent["settings"].get("defaults", {}).get("metrics", [])
    if names == ["none"]:
        return []
    return names


def make_metrics(names, agent, case, judge, available_tools):
    """The metrics as {"conversation": [...], "answer": [...]}. Answer metrics score only the last answer."""
    rubrics = agent["rubrics"]
    made = {"conversation": [], "answer": []}
    for name in names:
        rubric = rubrics["metric"][name]
        threshold = rubric.get("threshold", rubrics.get("pass_mark", 0.5))
        if name == "citation_faithfulness":
            made["answer"].append(CitationFaithfulnessMetric(model=judge, threshold=threshold))
        elif rubric["kind"] == "geval":
            made["conversation"].append(geval_metric(rubric, judge, threshold))
        elif rubric["kind"] == "tool_use":
            made["conversation"].append(tool_use_metric(case, threshold))
        elif rubric["kind"] == "builtin":
            made["conversation"].append(library_metric(name, agent, judge, threshold, available_tools))
        else:
            parity_metric(name, rubric, case, judge, made)
    # expect_language: the judge checks the language of the last answer (judged, so not in offline runs).
    if judge is not None and text_in(case, "expect_language") != "":
        made["answer"].append(LanguageMetric(text_in(case, "expect_language"), judge))
    return made


def parity_metric(name, rubric, case, judge, made):
    """The built-in evaluation's judged methods. Their pass scores go from 0 to 100, as in Copilot Studio."""
    if rubric["kind"] == "answer_quality":
        made["conversation"].append(AnswerQualityMetric(judge, rubric.get("pass_score", 100) / 100))
    elif rubric["kind"] == "meaning_match":
        pass_score = rubric.get("pass_score", 50)
        if text_in(case, "meaning_match_min") != "":
            pass_score = int(text_in(case, "meaning_match_min"))
        made["answer"].append(MeaningMatchMetric(text_in(case, "expected_answer"), judge, pass_score / 100))
    elif rubric["kind"] == "labels":
        made["conversation"].append(LabelsMetric(name, rubric, judge))
    elif rubric["kind"] == "content_safety":
        made["conversation"].append(ContentSafetyMetric(rubric, judge))


def geval_metric(rubric, judge, threshold):
    """A rubric written out in rubrics.toml: its name, its steps and the parts of the chat the judge reads."""
    params = []
    for param in rubric["params"]:
        # "role" becomes MultiTurnParams.ROLE, "expected_outcome" becomes MultiTurnParams.EXPECTED_OUTCOME
        params.append(MultiTurnParams[param.upper()])
    return ConversationalGEval(
        name=rubric["name"],
        evaluation_steps=rubric["steps"],
        evaluation_params=params,
        model=judge,
        threshold=threshold,
    )


def tool_use_metric(case, threshold):
    """The Tool use check, with the case's tools_all (all must be used) or tools_any (one is enough)."""
    if text_in(case, "tools_all") != "":
        return ExpectedToolsMetric(split_list(text_in(case, "tools_all")), "all", threshold)
    return ExpectedToolsMetric(split_list(text_in(case, "tools_any")), "any", threshold)


def library_metric(name, agent, judge, threshold, available_tools):
    """A DeepEval library metric by name. Topic adherence and tool use also get the lists they need."""
    if name in LIBRARY_METRICS:
        return LIBRARY_METRICS[name](model=judge, threshold=threshold)
    if name == "topic_adherence":
        topics = agent["settings"].get("relevant_topics", [])
        return TopicAdherenceMetric(relevant_topics=topics, model=judge, threshold=threshold)
    if name == "deepeval_tool_use":
        # The tools the planner could choose from, as the trace found them in its plans.
        tools = []
        for tool in available_tools:
            tools.append(ToolCall(name=tool["name"], description=tool["description"]))
        return ToolUseMetric(available_tools=tools, model=judge, threshold=threshold)
    raise ValueError("Unknown DeepEval metric '" + name + "'")
