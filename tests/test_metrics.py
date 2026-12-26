"""Metrics and DeepEval test cases, built from a case, a chat and rubrics.toml. No judge is called."""

import copy
import json
from pathlib import Path

from deepeval import evaluate
from judge_fakes import form_judge, judge_named

from csevals import deepeval_case, journeys, metrics, project, trace_tools, transport_replay, validate_rubrics
from csevals.validate_cases import text_in

HERE = Path(__file__).resolve().parent
QUIZ = project.load_agent(HERE.parent / "examples" / "quiz" / "agents" / "quiz")
S1 = QUIZ["case_files"][0]["rows"][0]["values"]
RECORDING = transport_replay.load_recording(HERE / "fixtures" / "recordings" / "quiz_session1_full.json")
FULL_NAME = "contoso_LearningSessionQuiz.topic.StartSessionAssessment"


def test_metric_names_come_from_the_case_or_the_agents_defaults():
    assert metrics.metric_names(S1, QUIZ) == QUIZ["settings"]["defaults"]["metrics"]
    assert metrics.metric_names({"metrics": "quiz_flow; tool_use"}, QUIZ) == ["quiz_flow", "tool_use"]
    assert metrics.metric_names({"metrics": "none"}, QUIZ) == []


def test_a_journey_becomes_a_test_case_shaped_like_the_proof_of_concepts():
    chat, greeting = transport_replay.start(RECORDING)
    result = journeys.run_journey(QUIZ["journeys"]["take_quiz"], S1, transport_replay, chat, greeting, 7)
    test_case = deepeval_case.conversation_case(S1, QUIZ, result["turns"])

    turns = test_case.turns
    assert len(turns) == 45  # as in the proof of concept's runs
    assert turns[0].role == "assistant"  # the greeting
    assert turns[1].content == "Start assessment"
    assert turns[2].tools_called[0].name == FULL_NAME
    assert '"type": "AdaptiveCard"' in turns[2].content  # the category card, as JSON
    label, value = turns[3].content.split("\n", 1)
    assert label == "Card submission: pick 'Leadership & Culture'"
    assert json.loads(value) == {"actionSubmitId": "Continue", "categoryName": "<id-15>"}
    transcript = (QUIZ["folder"] / text_in(S1, "transcript_file")).read_text(encoding="utf-8")
    assert test_case.metadata == {"transcript": transcript}
    assert test_case.scenario == text_in(S1, "scenario")
    assert test_case.chatbot_role == QUIZ["settings"]["chatbot_role"]


def test_a_knowledge_chat_gets_retrieval_context_from_its_citations():
    passage = "Staff get 20 days of leave a year."
    citation = {"position": 1, "appearance": {"name": "Leave policy", "abstract": passage}}
    answer = {"type": "message", "text": "You get 20 days [1]."}
    answer["entities"] = [{"type": "https://schema.org/Message", "citation": [citation]}]
    question = {"type": "message", "text": "How many leave days do I get?"}
    turns = [
        {"note": "open a new chat", "sent": None, "replies": [{"type": "message", "text": "Hello."}]},
        {"note": "type 'How many leave days do I get?'", "sent": question, "replies": [answer]},
    ]
    test_case = deepeval_case.conversation_case({"case_id": "F01"}, QUIZ, turns)
    assert test_case.turns[2].retrieval_context == [passage]

    # citation_faithfulness scores one answer, so it gets the last question and answer on their own.
    single = deepeval_case.answer_case(test_case)
    assert single.input == "How many leave days do I get?"
    assert single.actual_output == "You get 20 days [1]."
    assert single.retrieval_context == [passage]


def test_tool_use_scores_without_a_judge():
    test_case = deepeval_case.conversation_case(S1, QUIZ, RECORDING["turns"])

    passing = metrics.tool_use_metric({"tools_all": "StartSessionAssessment"}, 0.75)
    assert passing.measure(test_case) == 1
    assert passing.reason == "Expected (all): StartSessionAssessment. Used: " + FULL_NAME + "."
    failing = metrics.tool_use_metric({"tools_any": "BookFlight"}, 0.75)
    assert failing.measure(test_case) == 0
    assert not failing.is_successful()
    empty = metrics.tool_use_metric({}, 0.75)
    empty.measure(test_case)
    assert empty.reason == "Invalid: this case has no tools_all or tools_any."


def test_deepeval_scores_a_quiz_test_case_offline():
    # Tool use needs no judge, so DeepEval's own evaluate() can run here without calling a model.
    test_case = deepeval_case.conversation_case(S1, QUIZ, RECORDING["turns"])
    result = evaluate(test_cases=[test_case], metrics=[metrics.tool_use_metric(S1, 0.75)])
    assert result.test_results[0].success


def test_topic_adherence_and_deepeval_tool_use_get_their_lists(monkeypatch):
    agent = copy.deepcopy(QUIZ)
    agent["settings"]["relevant_topics"] = ["Contoso Learning Sessions", "The session quiz"]
    for name in ["topic_adherence", "deepeval_tool_use", "citation_faithfulness"]:
        agent["rubrics"]["metric"][name] = {"kind": "builtin"}
    names = ["topic_adherence", "deepeval_tool_use", "citation_faithfulness"]
    available = trace_tools.available_tools_of(RECORDING["turns"])
    made = metrics.make_metrics(names, agent, S1, judge_named("sol", monkeypatch), available)

    topic_metric = made["conversation"][0]
    tools_metric = made["conversation"][1]
    assert topic_metric.relevant_topics == ["Contoso Learning Sessions", "The session quiz"]
    assert tools_metric.available_tools[0].name == FULL_NAME
    assert "Start assessment" in tools_metric.available_tools[0].description
    assert type(made["answer"][0]).__name__ == "CitationFaithfulnessMetric"


def test_topic_adherence_needs_relevant_topics():
    agent = copy.deepcopy(QUIZ)
    agent["rubrics"]["metric"]["topic_adherence"] = {"kind": "builtin"}
    problems = []
    validate_rubrics.check_rubrics(agent, problems)
    problem = "agents/quiz/rubrics.toml [metric.topic_adherence]: needs relevant_topics in agent.toml"
    assert problems == [problem]


def test_rubrics_build_the_built_in_evaluations_methods():
    agent = copy.deepcopy(QUIZ)
    labels = [{"name": "Compliant", "pass": True}, {"name": "Noncompliant", "pass": False}]
    agent["rubrics"]["metric"]["quality"] = {"kind": "answer_quality", "pass_score": 70}
    agent["rubrics"]["metric"]["same"] = {"kind": "meaning_match"}
    agent["rubrics"]["metric"]["hr"] = {"kind": "labels", "instructions": "Check it.", "labels": labels}
    agent["rubrics"]["metric"]["safety"] = {"kind": "content_safety"}
    case = {"expected_answer": "Twenty days.", "meaning_match_min": "60", "expect_language": "English"}
    made = metrics.make_metrics(["quality", "same", "hr", "safety"], agent, case, form_judge({}), [])

    names = []
    thresholds = []
    for metric in made["conversation"] + made["answer"]:
        names.append(metric.__name__)
        thresholds.append(metric.threshold)
    assert names == ["Answer quality", "hr", "Content safety", "Meaning match", "Language"]
    # Pass scores go from 0 to 100, and the case's meaning_match_min wins over the rubric's.
    assert thresholds == [0.7, 1, 1, 0.6, 1]

    # Without a pass_score, Answer quality needs all four criteria and Meaning match 50, as in Copilot Studio.
    agent["rubrics"]["metric"]["quality"] = {"kind": "answer_quality"}
    case = {"expected_answer": "Twenty days."}
    made = metrics.make_metrics(["quality", "same"], agent, case, form_judge({}), [])
    assert made["conversation"][0].threshold == 1.0
    assert made["answer"][0].threshold == 0.5


def test_the_quiz_metrics_are_the_proof_of_concepts(monkeypatch):
    # The proof of concept's quiz metric pack, read once from its code: class, name, steps, inputs and pass
    # mark of each metric. The two written rubrics, their steps and the 0.75 pass mark must never change.
    fixture = json.loads((HERE / "fixtures" / "poc_quiz_metrics.json").read_text(encoding="utf-8"))
    names = QUIZ["settings"]["defaults"]["metrics"]
    made = metrics.make_metrics(names, QUIZ, S1, judge_named("sol", monkeypatch), [])

    found = []
    for metric in made["conversation"] + made["answer"]:
        entry = {"class": type(metric).__name__, "threshold": metric.threshold}
        if entry["class"] == "ConversationalGEval":
            entry["name"] = metric.name
            entry["evaluation_steps"] = metric.evaluation_steps
            params = []
            for param in metric.evaluation_params:
                params.append(param.name)
            entry["evaluation_params"] = params
        if entry["class"] == "ExpectedToolsMetric":
            entry["name"] = metric.__name__
            entry["match"] = metric.match
        found.append(entry)
    assert found == fixture["metrics"]
