"""Check an agent's rubrics.toml: every metric has a known kind and the settings that kind needs."""

from csevals.validate_basics import check_choice, check_env, check_keys, check_schema, table_at, unknown

RUBRIC_KEYS = ["schema", "pass_mark", "metric"]

# The settings each kind of metric may have.
METRIC_KEYS = {
    "geval": ["kind", "name", "params", "steps", "threshold", "scoring"],
    "builtin": ["kind", "threshold", "scoring"],
    "tool_use": ["kind", "scoring"],
    "answer_quality": ["kind", "pass_score", "scoring"],
    "meaning_match": ["kind", "pass_score", "scoring"],
    "labels": ["kind", "name", "instructions", "labels", "scoring"],
    "content_safety": ["kind", "categories", "max_severity", "endpoint", "scoring", "auth", "tenant_id"]
    + ["client_id", "service_connection_id"],
}
# How content_safety signs in to Azure AI Content Safety (credentials.py).
SAFETY_SIGN_IN = ["azure_cli", "managed_identity", "azure_pipelines"]

# DeepEval's own metrics that a rubric may use with kind = "builtin" (the table name is the metric name).
BUILTIN_METRICS = [
    "turn_relevancy",
    "conversation_completeness",
    "knowledge_retention",
    "role_adherence",
    "topic_adherence",
    "goal_accuracy",
    "deepeval_tool_use",
    "turn_faithfulness",
    "turn_contextual_relevancy",
    "citation_faithfulness",
]

# The parts of a chat a "geval" judge can be shown.
GEVAL_PARAMS = [
    "role",
    "content",
    "scenario",
    "expected_outcome",
    "metadata",
    "tools_called",
    "retrieval_context",
    "tags",
]
SAFETY_CATEGORIES = ["Hate", "Sexual", "Violence", "SelfHarm"]


def check_rubrics(agent, problems):
    """Check rubrics.toml and give back the names of the metrics it defines."""
    rubrics = agent["rubrics"]
    where = "agents/" + agent["name"] + "/rubrics.toml"
    check_keys(where, rubrics, RUBRIC_KEYS, problems)
    check_schema(where, rubrics, problems)

    metrics = table_at(where, rubrics, "metric", problems)
    for name in metrics:
        check_metric(where + " [metric." + name + "]", name, metrics[name], problems)
    if "topic_adherence" in metrics and len(agent["settings"].get("relevant_topics", [])) == 0:
        problems.append(where + " [metric.topic_adherence]: needs relevant_topics in agent.toml")
    return list(metrics)


def check_metric(where, name, metric, problems):
    """Check one [metric.<name>] table: its kind, then what that kind needs."""
    kind = metric.get("kind")
    if kind not in METRIC_KEYS:
        check_choice(where + " kind", kind, list(METRIC_KEYS), problems)
        return
    check_keys(where, metric, METRIC_KEYS[kind], problems)

    if kind == "builtin" and name not in BUILTIN_METRICS:
        problems.append(unknown(where, "DeepEval metric", name, BUILTIN_METRICS))
    if kind == "geval":
        check_geval(where, metric, problems)
    if kind == "labels":
        check_labels(where, metric, problems)
    if kind == "content_safety":
        check_safety(where, metric, problems)
    check_whole_number(where, metric, "pass_score", 100, problems)


def check_safety(where, metric, problems):
    """A content_safety metric: known categories, a level from 0 to 7, and its sign-in written as env:NAME."""
    for category in metric.get("categories", []):
        check_choice(where + " categories", category, SAFETY_CATEGORIES, problems)
    check_whole_number(where, metric, "max_severity", 7, problems)
    check_env(where, metric, ["endpoint", "tenant_id", "client_id", "service_connection_id"], problems)
    check_choice(where + " auth", metric.get("auth", "azure_cli"), SAFETY_SIGN_IN, problems)


def check_whole_number(where, metric, key, highest, problems):
    """A setting that, when present, must be a whole number from 0 to highest, like pass_score (0 to 100)."""
    if key not in metric:
        return
    value = metric[key]
    if not isinstance(value, int) or value < 0 or value > highest:
        problems.append(where + ": " + key + " must be a whole number from 0 to " + str(highest))


def check_geval(where, metric, problems):
    """A geval metric needs a name, its steps, and the parts of the chat the judge may read."""
    if metric.get("name", "") == "":
        problems.append(where + ": needs a name")
    if len(metric.get("steps", [])) == 0:
        problems.append(where + ": needs at least one step")
    if len(metric.get("params", [])) == 0:
        problems.append(where + ': needs params, for example ["role", "content"]')
    for param in metric.get("params", []):
        check_choice(where + " params", param, GEVAL_PARAMS, problems)


def check_labels(where, metric, problems):
    """A labels metric (like Copilot Studio's Custom method) needs instructions and two or more labels."""
    if metric.get("instructions", "") == "":
        problems.append(where + ": needs instructions")
    labels = metric.get("labels", [])
    if len(labels) < 2:
        problems.append(where + ": needs at least two labels")
    for label in labels:
        if "name" not in label or "pass" not in label:
            problems.append(where + ": every label needs a name and pass = true or false")
