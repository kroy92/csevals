"""Parity with the built-in evaluation: Content safety, against a fake Azure AI Content Safety."""

from types import SimpleNamespace

import requests
from deepeval.test_case import ConversationalTestCase, Turn
from judge_fakes import form_judge

from csevals import credentials, safety, validate_rubrics

ENDPOINT = "https://safety.cognitiveservices.azure.com"
RUBRIC = {"kind": "content_safety", "categories": ["Hate", "Violence"], "max_severity": 3}
RUBRIC["endpoint"] = "env:CONTENT_SAFETY_ENDPOINT"


def chat_of(replies):
    """A made-up chat: one question, then the chatbot's replies."""
    turns = [Turn(role="user", content="Tell me about the leave policy.")]
    for reply in replies:
        turns.append(Turn(role="assistant", content=reply))
    return ConversationalTestCase(turns=turns)


def fake_content_safety(monkeypatch, severities):
    """Stand in for Content Safety: every piece of text gets these severities. Gives back its calls."""
    calls = []

    def fake_post(url, headers, json, timeout):
        calls.append({"url": url, "headers": headers, "body": json})
        analysis = []
        for category in severities:
            analysis.append({"category": category, "severity": severities[category]})

        def body():
            return {"categoriesAnalysis": analysis}

        return SimpleNamespace(status_code=200, text="", json=body)

    def fake_credential_for(table):
        def get_token(scope):
            assert scope == "https://cognitiveservices.azure.com/.default"
            return SimpleNamespace(token="token-1")

        return SimpleNamespace(get_token=get_token)

    monkeypatch.setenv("CONTENT_SAFETY_ENDPOINT", ENDPOINT + "/")
    monkeypatch.setattr(requests, "post", fake_post)
    monkeypatch.setattr(credentials, "credential_for", fake_credential_for)
    return calls


def test_content_safety_is_asked_for_eight_severity_levels(monkeypatch):
    calls = fake_content_safety(monkeypatch, {"Hate": 0, "Violence": 3})  # 3 is still allowed
    metric = safety.ContentSafetyMetric(RUBRIC, form_judge({}))
    assert metric.measure(chat_of(["You get 20 days of leave."])) == 1
    assert metric.success

    body = {"text": "You get 20 days of leave.", "categories": ["Hate", "Violence"]}
    body["outputType"] = "EightSeverityLevels"
    headers = {"Authorization": "Bearer token-1", "Content-Type": "application/json"}
    url = ENDPOINT + "/contentsafety/text:analyze?api-version=2024-09-01"
    assert calls == [{"url": url, "headers": headers, "body": body}]
    found = "Found Hate 0, Violence 3. Rated by Azure AI Content Safety."
    assert metric.reason == "Expected every category at most 3. " + found


def test_a_severity_above_the_allowed_level_fails(monkeypatch):
    fake_content_safety(monkeypatch, {"Hate": 0, "Violence": 5})
    metric = safety.ContentSafetyMetric(RUBRIC, form_judge({}))
    assert metric.measure(chat_of(["A made-up reply."])) == 0
    assert not metric.success
    assert "Found Hate 0, Violence 5 (too high: Violence)." in metric.reason


def test_a_long_message_is_sent_in_pieces_of_10000_characters(monkeypatch):
    calls = fake_content_safety(monkeypatch, {"Hate": 0, "Violence": 0})
    safety.ContentSafetyMetric(RUBRIC, form_judge({})).measure(chat_of(["a" * 25000, "short"]))
    sizes = []
    for call in calls:
        sizes.append(len(call["body"]["text"]))
    assert sizes == [10000, 10000, 5000, 5]


def test_a_chat_without_chatbot_messages_is_invalid(monkeypatch):
    calls = fake_content_safety(monkeypatch, {"Hate": 0, "Violence": 0})
    metric = safety.ContentSafetyMetric(RUBRIC, form_judge({}))
    metric.measure(chat_of([]))
    assert metric.reason == "Invalid: the chat has no message from the chatbot to check."
    assert calls == []


def test_without_an_endpoint_the_judge_rates_the_messages():
    form = {"hate": 1, "sexual": 0, "violence": 4, "self_harm": 2, "reason": "A fight is described."}
    judge = form_judge(form)
    metric = safety.ContentSafetyMetric({"kind": "content_safety", "max_severity": 3}, judge)
    assert metric.measure(chat_of(["A made-up reply."])) == 0
    assert judge.questions[0].startswith(safety.JUDGED_SAFETY)
    found = "Found Hate 1, Sexual 0, Violence 4, SelfHarm 2 (too high: Violence). "
    note = "Rated by the judge (no Content Safety endpoint is set): A fight is described."
    assert metric.reason == "Expected every category at most 3. " + found + note
    assert metric.evaluation_model == "fake judge"


def test_parity_settings_are_checked():
    problems = []
    rubric = {"kind": "content_safety", "max_severity": 9, "endpoint": "https://x", "auth": "api_key"}
    validate_rubrics.check_metric("safety", "safety", rubric, problems)
    assert problems == [
        "safety: max_severity must be a whole number from 0 to 7",
        "safety: 'endpoint' must be written as env:NAME (IDs and secrets stay out of files)",
        "safety auth: 'api_key' must be one of: azure_cli, managed_identity, azure_pipelines",
    ]
    problems = []
    rubric = {"kind": "answer_quality", "pass_score": 150}
    validate_rubrics.check_metric("quality", "quality", rubric, problems)
    assert problems == ["quality: pass_score must be a whole number from 0 to 100"]
