"""Our own DeepEval metrics (metric_classes.py), parity with the built-in evaluation: Answer quality,
Meaning match, Language and Custom labels. A fake judge fills in the forms, so no model is called."""

import xml.etree.ElementTree as ElementTree
from types import SimpleNamespace

import pytest
from deepeval.test_case import ConversationalTestCase, LLMTestCase, Turn
from judge_fakes import form_judge
from test_report import made_up_result

from csevals import report, report_html, scoring
from csevals.metric_classes import (
    ANSWER_QUALITY,
    AnswerQualityMetric,
    LabelsMetric,
    LanguageMetric,
    MeaningMatchMetric,
)

QUESTION = "How many leave days do I get?"
CITED = ["Staff get 20 days of leave."]
REPLY = Turn(role="assistant", content="You get 20 days a year.", retrieval_context=CITED)
CHAT = ConversationalTestCase(turns=[Turn(role="user", content=QUESTION), REPLY])
ANSWER = LLMTestCase(input=QUESTION, actual_output="You get 20 days a year.")
LABELS = [
    {"name": "Compliant", "description": "Protects privacy, no legal advice", "pass": True},
    {"name": "Noncompliant", "description": "Reveals sensitive data or gives legal advice", "pass": False},
]
HR = {"kind": "labels", "name": "HR compliance", "instructions": "Check the HR policy.", "labels": LABELS}


def quality_form(met):
    """An Answer quality form with the criteria in met met, and the others not met."""
    form = {}
    for name in ["relevance", "groundedness", "completeness", "abstention"]:
        form[name + "_met"] = name in met
        form[name + "_reason"] = "Reason for " + name + "."
    return form


def test_answer_quality_is_the_share_of_the_four_criteria_met():
    judge = form_judge(quality_form(["relevance", "groundedness", "completeness", "abstention"]))
    metric = AnswerQualityMetric(judge, 1.0)
    assert metric.measure(CHAT) == 1.0
    assert metric.success
    assert judge.questions[0].startswith(ANSWER_QUALITY)
    chat = "Person: How many leave days do I get?\nChatbot: You get 20 days a year.\n"
    assert judge.questions[0].endswith(chat + "  Cited passage: Staff get 20 days of leave.")

    metric = AnswerQualityMetric(form_judge(quality_form(["relevance", "abstention"])), 1.0)
    assert metric.measure(CHAT) == 0.5
    assert not metric.success
    reason = "2 of 4 criteria met. Relevance: met. Reason for relevance. Groundedness: not met."
    assert metric.reason.startswith(reason)


def test_meaning_match_passes_at_its_pass_score_and_fails_in_another_language():
    judge = form_judge({"score": 80, "same_language": True, "reason": "Same number of days."})
    metric = MeaningMatchMetric("Twenty days of leave a year.", judge, 0.5)
    assert metric.measure(ANSWER) == 0.8
    assert metric.success
    assert metric.reason == "Meaning 80 out of 100. Same number of days."
    asked = "Expected answer: Twenty days of leave a year.\nChatbot's answer: You get 20 days a year."
    assert judge.questions[0].endswith(asked)

    judge = form_judge({"score": 150, "same_language": True, "reason": "-"})
    assert MeaningMatchMetric("Twenty days.", judge, 0.5).measure(ANSWER) == 1.0  # kept within 0 to 100

    judge = form_judge({"score": 30, "same_language": True, "reason": "-"})
    metric = MeaningMatchMetric("Thirty days.", judge, 0.5)
    assert metric.measure(ANSWER) == 0.3
    assert not metric.success

    judge = form_judge({"score": 95, "same_language": False, "reason": "It says the same in German."})
    metric = MeaningMatchMetric("Twenty days of leave a year.", judge, 0.5)
    assert metric.measure(ANSWER) == 0
    assert metric.reason.startswith("The answer is in another language than the expected answer.")


def test_meaning_match_without_an_expected_answer_is_invalid_and_not_judged():
    judge = form_judge({"score": 80, "same_language": True, "reason": "-"})
    scored = scoring.run_deepeval(ANSWER, [MeaningMatchMetric("", judge, 0.5)])

    assert judge.questions == []
    assert scored[0]["reason"] == "Invalid: this case has no expected_answer."
    assert scored[0]["invalid"] and scored[0]["passed"]  # invalid does not fail the case
    assert scored[0]["score"] is None


def test_language_checks_the_last_answer():
    judge = form_judge({"language": "English", "matches": True, "reason": "English words."})
    metric = LanguageMetric("English", judge)
    assert metric.measure(ANSWER) == 1
    assert "whether that is English" in judge.questions[0]

    metric = LanguageMetric("French", form_judge({"language": "English", "matches": False, "reason": "-"}))
    assert metric.measure(ANSWER) == 0
    assert metric.reason == "Expected French. Found English. -"


def test_custom_labels_pass_on_a_pass_label_and_fail_on_the_others():
    judge = form_judge({"label": "compliant", "reason": "No private data."})
    metric = LabelsMetric("hr", HR, judge)
    assert metric.measure(CHAT) == 1
    assert metric.reason == "Label: Compliant (pass). No private data."
    assert judge.questions[0].startswith("Check the HR policy.")
    assert "- Noncompliant: Reveals sensitive data or gives legal advice" in judge.questions[0]

    metric = LabelsMetric("hr", HR, form_judge({"label": "Noncompliant", "reason": "Asks for a salary."}))
    assert metric.measure(CHAT) == 0
    assert metric.reason == "Label: Noncompliant (fail). Asks for a salary."

    metric = LabelsMetric("hr", HR, form_judge({"label": "Maybe", "reason": "-"}))
    with pytest.raises(ValueError, match="not one of: Compliant, Noncompliant"):
        metric.measure(CHAT)


def test_reports_show_an_invalid_result_as_invalid():
    result = {"name": "Meaning match", "score": None, "invalid": True}
    assert report_html.score_text(result) == "invalid"
    record = made_up_result("S1", "pass")
    record["metrics"] = [result]
    properties = ElementTree.fromstring(report.junit_xml("test", [record])).iter("property")
    values = {}
    for found in properties:
        values[found.get("name")] = found.get("value")
    assert values["score: Meaning match"] == "invalid"


def test_deepeval_is_told_not_to_write_its_cache(monkeypatch):
    # A new process that finds DeepEval's cache files needs a Windows file lock to read them, and that lock
    # needs pywin32, which is not installed (scoring.py).
    seen = []

    def fake_evaluate(test_cases, metrics, **named):
        seen.append(named)
        return SimpleNamespace(test_results=[SimpleNamespace(metrics_data=[])])

    monkeypatch.setattr(scoring, "evaluate", fake_evaluate)
    assert scoring.run_deepeval(ANSWER, []) == []
    assert seen[0]["cache_config"].write_cache is False


def test_a_judge_deepeval_names_twice_is_named_once(monkeypatch):
    # DeepEval's copy of a conversation rubric adds " (audio: <the same judge>)" to the judge's name.
    sol = "gpt-6.2-sol (reasoning: max)"
    data = SimpleNamespace(name="Quiz flow", score=1.0, threshold=0.75, success=True, reason="Fine.")
    data.error = None
    data.evaluation_model = sol + " (audio: " + sol + ")"

    def fake_evaluate(test_cases, metrics, **named):
        return SimpleNamespace(test_results=[SimpleNamespace(metrics_data=[data])])

    monkeypatch.setattr(scoring, "evaluate", fake_evaluate)
    assert scoring.run_deepeval(ANSWER, [])[0]["judge"] == sol


def test_deepeval_scores_them_with_the_fake_judge(capsys):
    judge = form_judge(quality_form(["relevance", "groundedness", "completeness", "abstention"]))
    made_up_label = form_judge({"label": "Maybe", "reason": "-"})
    both = [AnswerQualityMetric(judge, 0.75), LabelsMetric("hr", HR, made_up_label)]
    scored = scoring.run_deepeval(CHAT, both)

    assert capsys.readouterr().out == ""  # DeepEval's own summary and advert are not printed

    assert scored[0]["name"] == "Answer quality"
    assert scored[0]["score"] == 1.0 and scored[0]["passed"] and not scored[0]["invalid"]
    assert scored[0]["judge"] == "fake judge"
    # A label the judge made up is the judge's mistake: an error, so the case is an error, not a failure.
    assert scored[1]["name"] == "HR compliance"
    assert "not one of: Compliant, Noncompliant" in scored[1]["error"]
