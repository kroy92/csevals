"""csevals doctor: it names what each sign-in uses and which variables are set, and never prints a value."""

from run_helpers import copy_example

import csevals
from csevals import cli, doctor

SECRET = "made-up-app-secret-123"
# Every variable a copy of the quiz example names once its agent signs in with an app secret.
PROJECT_VALUES = {
    "COPILOTSTUDIOAGENT__ENVIRONMENTID": "environment-1",
    "COPILOTSTUDIOAGENT__SCHEMANAME": "cr123_quiz",
    "COPILOTSTUDIOAGENT__TENANTID": "tenant-1",
    "COPILOTSTUDIOAGENT__AGENTAPPID": "client-1",
    "QUIZ_TEST_USER": "learner@contoso.com",
    "QUIZ_APP_SECRET": SECRET,
    "DATAVERSE_URL": "https://org.crm.dynamics.com",
    "JUDGE_FOUNDRY_URL": "https://judges.services.ai.azure.com",
}


def app_project(tmp_path, monkeypatch, names_set):
    """A copy of the quiz example whose agent signs in as an app with a secret; only names_set are set."""
    folder = copy_example(tmp_path)
    agent_file = folder / "agents" / "quiz" / "agent.toml"
    text = agent_file.read_text(encoding="utf-8")
    app_sign_in = 'method = "app_secret"\nsecret = "env:QUIZ_APP_SECRET"'
    text = text.replace('method = "user_device_code"', app_sign_in)
    agent_file.write_text(text, encoding="utf-8")
    for name in PROJECT_VALUES:
        monkeypatch.delenv(name, raising=False)
        if name in names_set:
            monkeypatch.setenv(name, PROJECT_VALUES[name])
    return folder


def test_doctor_names_each_credential_and_prints_no_value(tmp_path, monkeypatch, capsys):
    folder = app_project(tmp_path, monkeypatch, ["QUIZ_APP_SECRET"])
    assert cli.main(["doctor", str(folder)]) == 3  # some variables are not set
    printed = capsys.readouterr().out

    assert printed.startswith("csevals " + csevals.__version__ + " · Python ")
    assert "Agent quiz: transport agents_sdk (cloud Prod, published agent)" in printed
    assert "  sign-in app_secret: azure-identity ClientSecretCredential" in printed
    assert "application permission CopilotStudio.Copilots.Invoke" in printed
    assert "  QUIZ_APP_SECRET: set" in printed and "  DATAVERSE_URL: not set" in printed
    assert "Judge sol (foundry_gpt, gpt-6.2-sol): sign-in azure_cli" in printed
    # COPILOTSTUDIOAGENT__TENANTID is named by the agent and by its side effects, and counted once: 7, not 8.
    assert "7 environment variables not set" in printed
    assert SECRET not in printed


def test_doctor_says_so_when_every_variable_is_set(tmp_path, monkeypatch, capsys):
    folder = app_project(tmp_path, monkeypatch, list(PROJECT_VALUES))
    assert cli.main(["doctor", str(folder)]) == 0
    printed = capsys.readouterr().out
    assert "Every environment variable the project names is set." in printed
    for name in PROJECT_VALUES:
        assert PROJECT_VALUES[name] not in printed


def test_doctor_reads_the_projects_env_file(tmp_path, monkeypatch, capsys):
    folder = app_project(tmp_path, monkeypatch, [])
    (folder / ".env").write_text("QUIZ_APP_SECRET=" + SECRET + "\n", encoding="utf-8")  # a made-up .env
    cli.main(["doctor", str(folder)])
    printed = capsys.readouterr().out
    assert "  QUIZ_APP_SECRET: set" in printed and SECRET not in printed


def test_doctor_lists_the_variables_a_sign_in_reads_by_itself(capsys):
    auth = {"method": "app_azure_pipelines", "tenant_id": "env:HR_TENANT", "client_id": "env:HR_CLIENT"}
    auth["service_connection_id"] = "env:HR_CONNECTION"
    agent = {"name": "hr", "settings": {"connection": {"transport": "agents_sdk"}, "auth": auth}}
    agent["side_effects"] = None
    missing = []
    doctor.agent_report(agent, missing)
    assert missing == ["HR_TENANT", "HR_CLIENT", "HR_CONNECTION", "SYSTEM_ACCESSTOKEN"]
    assert "  sign-in app_azure_pipelines: azure-identity AzurePipelinesCredential" in capsys.readouterr().out


def test_doctor_needs_one_project_folder(tmp_path, capsys):
    assert cli.main(["doctor"]) == 2
    assert cli.main(["doctor", str(tmp_path)]) == 2  # no project.toml there
    assert "Usage: csevals doctor <project folder>" in capsys.readouterr().out
