"""csevals signin, and what csevals check says about user sign-in settings. A fake MSAL answers."""

from msal_fakes import DEVICE_MESSAGE, TEST_USER, TOKEN, fake_msal, signed_in_as
from run_helpers import copy_example, forget_after_test

from csevals import cli, validate_agent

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
