"""User sign-in (auth_user.py) against a fake MSAL (sign_in_fakes.py), csevals signin, and what csevals
check says about user sign-in settings. Nothing reaches Microsoft Entra ID."""

import pytest
from run_helpers import copy_example, forget_after_test
from sign_in_fakes import DEVICE_MESSAGE, TEST_USER, TOKEN, agent_with, fake_msal, signed_in_as

from csevals import auth_user, cli, validate_agent

SCOPE = "https://api.powerplatform.com/.default"


def test_the_saved_sign_in_of_the_test_user_is_used(monkeypatch, tmp_path, capsys):
    # Another account signed in first: the proof of concept would have used it.
    happened = fake_msal(monkeypatch, ["someone@contoso.com", "Learner@Contoso.com"], {})
    agent = agent_with("user_device_code", "Prod")
    assert auth_user.get_token(agent, tmp_path, SCOPE, False) == TOKEN
    assert happened["silent"] == ["Learner@Contoso.com"]
    assert capsys.readouterr().out == ""


def test_without_a_saved_sign_in_a_run_never_asks(monkeypatch, tmp_path):
    happened = fake_msal(monkeypatch, [], signed_in_as(TEST_USER))
    with pytest.raises(RuntimeError, match="^sign-in: there is no saved sign-in for the agent's test user"):
        auth_user.get_token(agent_with("user_device_code", "Prod"), tmp_path, SCOPE, False)
    assert happened["device_flows"] == 0


def test_a_device_code_sign_in_prints_only_microsofts_message(monkeypatch, tmp_path, capsys):
    happened = fake_msal(monkeypatch, [], signed_in_as(TEST_USER))
    assert auth_user.get_token(agent_with("user_device_code", "Prod"), tmp_path, SCOPE, True) == TOKEN
    printed = capsys.readouterr().out
    assert printed == DEVICE_MESSAGE + "\n"
    assert TOKEN not in printed and TEST_USER not in printed
    assert happened["device_flows"] == 1


def test_another_account_is_refused_and_forgotten(monkeypatch, tmp_path, capsys):
    happened = fake_msal(monkeypatch, [], signed_in_as("someone@contoso.com"))
    agent = agent_with("user_device_code", "Prod")
    with pytest.raises(RuntimeError, match="another account than the test user") as caught:
        auth_user.get_token(agent, tmp_path, SCOPE, True)
    assert TOKEN not in str(caught.value) and TOKEN not in capsys.readouterr().out
    assert happened["removed"] == ["someone@contoso.com"]

    # The other account's sign-in is gone, so a run can't use it later.
    with pytest.raises(RuntimeError, match="no saved sign-in"):
        auth_user.get_token(agent, tmp_path, SCOPE, False)


def test_the_browser_sign_in_suggests_the_test_user(monkeypatch, tmp_path):
    # Entra ID may write the user name in other letter case; it is still the test user.
    happened = fake_msal(monkeypatch, [], signed_in_as("Learner@Contoso.com"))
    assert auth_user.get_token(agent_with("user_browser", "Prod"), tmp_path, SCOPE, True) == TOKEN
    assert happened["browser_hints"] == [TEST_USER]
    assert happened["device_flows"] == 0


def test_user_cached_signs_in_with_a_device_code_only_when_asked(monkeypatch, tmp_path):
    # csevals signin asks, and saves the sign-in that a pipeline's runs (user_cached) use from then on.
    happened = fake_msal(monkeypatch, [], signed_in_as(TEST_USER))
    agent = agent_with("user_cached", "Prod")
    assert auth_user.get_token(agent, tmp_path, SCOPE, True) == TOKEN
    assert auth_user.get_token(agent, tmp_path, SCOPE, False) == TOKEN
    assert happened["device_flows"] == 1


def test_a_failed_sign_in_gives_microsofts_reason(monkeypatch, tmp_path):
    fake_msal(monkeypatch, [], {"error": "access_denied", "error_description": "The user declined."})
    with pytest.raises(RuntimeError, match="^sign-in: The user declined.$"):
        auth_user.get_token(agent_with("user_device_code", "Prod"), tmp_path, SCOPE, True)


def test_each_project_agent_and_user_has_its_own_cache_file(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    one = auth_user.cache_path(tmp_path / "hr", "quiz", TEST_USER)
    assert one.parent == tmp_path / "csevals" / "sign-ins"
    assert "@" not in one.name and "learner" not in one.name
    assert one == auth_user.cache_path(tmp_path / "hr", "quiz", "LEARNER@contoso.com")
    assert one != auth_user.cache_path(tmp_path / "hr", "quiz", "someone@contoso.com")
    assert one != auth_user.cache_path(tmp_path / "hr", "faq", TEST_USER)
    assert one != auth_user.cache_path(tmp_path / "it", "quiz", TEST_USER)


def test_the_sign_in_host_follows_the_cloud(monkeypatch, tmp_path):
    happened = fake_msal(monkeypatch, [TEST_USER], {})
    for cloud in ["Prod", "High", "Mooncake"]:
        auth_user.get_token(agent_with("user_cached", cloud), tmp_path, SCOPE, False)
    assert happened["authorities"] == [
        "https://login.microsoftonline.com/tenant-1",
        "https://login.microsoftonline.us/tenant-1",
        "https://login.partner.microsoftonline.cn/tenant-1",
    ]
    agent = agent_with("user_cached", "Ex")
    with pytest.raises(RuntimeError, match="doesn't know the sign-in host of cloud Ex"):
        auth_user.get_token(agent, tmp_path, SCOPE, False)
    agent["settings"]["auth"]["authority_host"] = "login.example.ex"
    auth_user.get_token(agent, tmp_path, SCOPE, False)
    assert happened["authorities"][-1] == "https://login.example.ex/tenant-1"


# The quiz example's env: names (the proof of concept's own .env names).
QUIZ_VALUES = {
    "COPILOTSTUDIOAGENT__ENVIRONMENTID": "environment-1",
    "COPILOTSTUDIOAGENT__SCHEMANAME": "cr123_quiz",
    "COPILOTSTUDIOAGENT__TENANTID": "tenant-1",
    "COPILOTSTUDIOAGENT__AGENTAPPID": "client-1",
    "QUIZ_TEST_USER": TEST_USER,
}


def set_quiz_values(monkeypatch):
    """Made-up values for the quiz example's env: names."""
    for name in QUIZ_VALUES:
        monkeypatch.setenv(name, QUIZ_VALUES[name])


def test_csevals_signin_saves_the_test_users_sign_in(monkeypatch, tmp_path, capsys):
    happened = fake_msal(monkeypatch, [], signed_in_as(TEST_USER))
    set_quiz_values(monkeypatch)
    folder = copy_example(tmp_path)

    assert cli.main(["signin", str(folder)]) == 0
    printed = capsys.readouterr().out
    assert DEVICE_MESSAGE in printed
    assert "Signed in for agent quiz. csevals run will use this saved sign-in." in printed
    assert TOKEN not in printed and TEST_USER not in printed
    assert happened["authorities"] == ["https://login.microsoftonline.com/tenant-1"]


def test_csevals_signin_reads_the_projects_env_file(monkeypatch, tmp_path, capsys):
    # A made-up .env in a copy of the example: on a laptop the env: values come from there.
    happened = fake_msal(monkeypatch, [], signed_in_as(TEST_USER))
    folder = copy_example(tmp_path)
    lines = ""
    for name in QUIZ_VALUES:
        forget_after_test(monkeypatch, name)  # the .env values are taken out again after the test
        lines = lines + name + "=" + QUIZ_VALUES[name] + "\n"
    (folder / ".env").write_text(lines, encoding="utf-8")

    assert cli.main(["signin", str(folder)]) == 0
    assert happened["authorities"] == ["https://login.microsoftonline.com/tenant-1"]
    assert TEST_USER not in capsys.readouterr().out


def test_csevals_signin_names_its_problems(monkeypatch, tmp_path, capsys):
    fake_msal(monkeypatch, [], signed_in_as("someone@contoso.com"))
    set_quiz_values(monkeypatch)
    folder = copy_example(tmp_path)

    assert cli.main(["signin", str(folder)]) == 3  # a sign-in problem
    assert cli.main(["signin", str(folder), "--agent", "nobody"]) == 2
    assert cli.main(["signin"]) == 2
    printed = capsys.readouterr().out
    assert "another account than the test user" in printed
    assert "No agent nobody in this project." in printed
    assert "someone@contoso.com" not in printed and TOKEN not in printed


def test_csevals_signin_skips_agents_that_sign_in_as_an_app(monkeypatch, tmp_path, capsys):
    happened = fake_msal(monkeypatch, [], signed_in_as(TEST_USER))
    set_quiz_values(monkeypatch)
    folder = copy_example(tmp_path)
    agent_file = folder / "agents" / "quiz" / "agent.toml"
    text = agent_file.read_text(encoding="utf-8")
    app_sign_in = 'method = "app_secret"\nsecret = "env:QUIZ_APP_SECRET"'
    text = text.replace('method = "user_device_code"', app_sign_in)
    agent_file.write_text(text, encoding="utf-8")

    assert cli.main(["signin", str(folder), "--agent", "quiz"]) == 0
    assert "Agent quiz signs in with app_secret: there is no user sign-in to save." in capsys.readouterr().out
    assert happened["authorities"] == []  # nothing was signed in


def test_csevals_check_names_missing_user_sign_in_settings():
    auth = {"method": "user_cached", "tenant_id": "env:T"}
    settings = {"schema": 1, "connection": {"transport": "agents_sdk", "cloud": "Rx"}, "auth": auth}
    problems = []
    validate_agent.check_agent_file({"name": "quiz", "settings": settings}, problems)
    where = "agents/quiz/agent.toml [auth]: "
    assert problems == [
        where + "user_cached needs client_id",
        where + "user_cached needs user",
        where + "cloud Rx needs authority_host, the host users sign in at",
    ]
