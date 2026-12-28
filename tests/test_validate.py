"""Tests for csevals check: the quiz example passes, and each kind of mistake is reported clearly."""

import shutil
from pathlib import Path

from run_helpers import set_column

from csevals import cli

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "quiz"


def copy_example(tmp_path):
    """A copy of the quiz example that a test is allowed to break."""
    folder = tmp_path / "quiz"
    shutil.copytree(EXAMPLE, folder)
    return folder


def change_file(path, old, new):
    """Replace some text in a file. The old text must be there, so the test really changes something."""
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")


def check(folder, capsys):
    """Run csevals check on a folder. Gives back the exit code and what was printed."""
    code = cli.main(["check", str(folder)])
    return code, capsys.readouterr().out


def test_quiz_example_is_ok(capsys):
    code, printed = check(EXAMPLE, capsys)
    assert code == 0, printed
    # 3 quiz sessions and the 6 single-turn checks of the proof of concept's preview (D7).
    assert "OK: 1 agent, 9 cases, 1 journey, 7 metrics, 2 side-effect checks" in printed


def test_check_needs_a_folder(capsys):
    assert cli.main(["check"]) == 2
    assert "Usage: csevals check" in capsys.readouterr().out


def test_misspelled_column(tmp_path, capsys):
    folder = copy_example(tmp_path)
    change_file(folder / "agents/quiz/cases/sessions.csv", "tools_all", "tool_all")
    code, printed = check(folder, capsys)
    assert code == 2
    assert "unknown column 'tool_all' (did you mean 'tools_all'?)" in printed


def test_written_out_id_is_refused_and_not_shown(tmp_path, capsys):
    folder = copy_example(tmp_path)
    fake_id = "11111111-2222-3333-4444-555555555555"
    change_file(folder / "agents/quiz/agent.toml", "env:COPILOTSTUDIOAGENT__TENANTID", fake_id)
    code, printed = check(folder, capsys)
    assert code == 2
    assert "'tenant_id' must be written as env:NAME" in printed
    assert fake_id not in printed


def test_unknown_transport(tmp_path, capsys):
    folder = copy_example(tmp_path)
    change_file(folder / "agents/quiz/agent.toml", 'transport = "agents_sdk"', 'transport = "agent_sdk"')
    code, printed = check(folder, capsys)
    assert code == 2
    assert "'agent_sdk' must be one of: agents_sdk, directline (did you mean 'agents_sdk'?)" in printed


def test_step_with_two_actions(tmp_path, capsys):
    folder = copy_example(tmp_path)
    change_file(folder / "agents/quiz/journeys/take_quiz.toml", 'send = "Yes"', 'send = "Yes"\nclick = "Yes"')
    code, printed = check(folder, capsys)
    assert code == 2
    assert "step 4: needs exactly one action" in printed


def test_misspelled_step_key(tmp_path, capsys):
    folder = copy_example(tmp_path)
    change_file(folder / "agents/quiz/journeys/take_quiz.toml", "max_cards", "max_card")
    code, printed = check(folder, capsys)
    assert code == 2
    assert "unknown key 'max_card' (did you mean 'max_cards'?)" in printed


def test_broken_pattern(tmp_path, capsys):
    folder = copy_example(tmp_path)
    change_file(folder / "agents/quiz/journeys/take_quiz.toml", "(PASS|FAIL)", "(PASS|FAIL")
    code, printed = check(folder, capsys)
    assert code == 2
    assert "stop_when_text: not a valid pattern" in printed


def test_tool_outcome_without_equals(tmp_path, capsys):
    # Renaming the tools_all column makes its values ("StartSessionAssessment") the values of tool_outcome.
    folder = copy_example(tmp_path)
    change_file(folder / "agents/quiz/cases/sessions.csv", ",tools_all,", ",tool_outcome,")
    code, printed = check(folder, capsys)
    assert code == 2
    assert "tool_outcome items look like Tool=state, not 'StartSessionAssessment'" in printed


def test_custom_checks_must_be_functions_in_checks_py(tmp_path, capsys):
    folder = copy_example(tmp_path)
    set_column(folder, "custom", {"S1": "custom:check_score_shown", "S2": "check_scroe_shown"})
    code, printed = check(folder, capsys)
    assert code == 2
    assert "the custom column names check_score_shown, but the agent has no checks.py" in printed

    checks = folder / "agents" / "quiz" / "checks.py"
    checks.write_text("def check_score_shown(case, trace):\n    return True, 'Shown.'\n", encoding="utf-8")
    code, printed = check(folder, capsys)
    assert code == 2
    assert "custom: unknown check 'check_scroe_shown' (did you mean 'check_score_shown'?)" in printed
    assert printed.count("unknown check") == 1  # S1 names a check that is there

    change_file(folder / "agents/quiz/cases/sessions.csv", "check_scroe_shown", "check_score_shown")
    code, printed = check(folder, capsys)
    assert code == 0, printed


def test_number_column_with_words(tmp_path, capsys):
    # Renaming the severity column makes its "critical" values the values of max_turn_ms.
    folder = copy_example(tmp_path)
    change_file(folder / "agents/quiz/cases/sessions.csv", ",severity,", ",max_turn_ms,")
    code, printed = check(folder, capsys)
    assert code == 2
    assert "max_turn_ms must be a whole number" in printed


def test_journey_variable_needs_a_column(tmp_path, capsys):
    folder = copy_example(tmp_path)
    change_file(
        folder / "agents/quiz/cases/sessions.csv",
        "case_id,title,rubric,category,",
        "case_id,title,rubric,topic,",
    )
    code, printed = check(folder, capsys)
    assert code == 2
    assert "journey 'take_quiz' needs a value in column 'category'" in printed


def test_missing_file(tmp_path, capsys):
    folder = copy_example(tmp_path)
    change_file(folder / "agents/quiz/cases/sessions.csv", "session_2.txt", "session_9.txt")
    code, printed = check(folder, capsys)
    assert code == 2
    assert "file not found: data/transcripts/session_9.txt" in printed


def test_backslash_path(tmp_path, capsys):
    folder = copy_example(tmp_path)
    change_file(
        folder / "agents/quiz/cases/sessions.csv",
        "data/transcripts/session_1.txt",
        "data\\transcripts\\session_1.txt",
    )
    code, printed = check(folder, capsys)
    assert code == 2
    assert "use forward slashes: data/transcripts/session_1.txt" in printed


def test_case_id_used_twice(tmp_path, capsys):
    folder = copy_example(tmp_path)
    change_file(folder / "agents/quiz/cases/sessions.csv", "\nS2,", "\nS1,")
    code, printed = check(folder, capsys)
    assert code == 2
    assert "case_id 'S1' is used twice" in printed


def test_default_metric_missing_from_rubrics(tmp_path, capsys):
    folder = copy_example(tmp_path)
    change_file(folder / "agents/quiz/agent.toml", '"tool_use"]', '"tools_use"]')
    code, printed = check(folder, capsys)
    assert code == 2
    assert "unknown metric 'tools_use' (did you mean 'tool_use'?)" in printed


def test_broken_toml_names_the_file(tmp_path, capsys):
    folder = copy_example(tmp_path)
    change_file(folder / "project.toml", 'name = "Learning quiz example"', 'name = "Learning quiz example')
    code, printed = check(folder, capsys)
    assert code == 2
    assert "project.toml: not valid TOML" in printed


def test_unknown_metric_kind(tmp_path, capsys):
    folder = copy_example(tmp_path)
    change_file(folder / "agents/quiz/rubrics.toml", 'kind = "tool_use"', 'kind = "tooluse"')
    code, printed = check(folder, capsys)
    assert code == 2
    assert "kind: 'tooluse' must be one of" in printed
    assert "(did you mean 'tool_use'?)" in printed


def test_unknown_library_metric(tmp_path, capsys):
    folder = copy_example(tmp_path)
    change_file(folder / "agents/quiz/rubrics.toml", "[metric.turn_relevancy]", "[metric.turn_relevance]")
    code, printed = check(folder, capsys)
    assert code == 2
    assert "unknown DeepEval metric 'turn_relevance' (did you mean 'turn_relevancy'?)" in printed


def test_judge_that_does_not_exist(tmp_path, capsys):
    folder = copy_example(tmp_path)
    change_file(folder / "project.toml", 'name = "sol"', 'name = "soll"')
    code, printed = check(folder, capsys)
    assert code == 2
    assert "unknown judge 'soll' (did you mean 'sol'?)" in printed


def test_agent_folder_that_does_not_exist(tmp_path, capsys):
    folder = copy_example(tmp_path)
    change_file(folder / "project.toml", 'agents = ["quiz"]', 'agents = ["quiz", "faq"]')
    code, printed = check(folder, capsys)
    assert code == 2
    assert "faq: folder not found (it is listed in project.toml)" in printed
