"""The preflight (preflight.py): before a live run's first chat, each problem stops it with its own exit
code. Fakes answer for MSAL, azure-identity, Direct Line and the judge's service, so nothing is called and no
chat is ever opened."""

from types import SimpleNamespace

from directline_fakes import fake_service
from judge_fakes import MODELS, fake_judge_service
from quiz_fakes import ready_project
from run_helpers import QUIZ_VALUES
from sign_in_fakes import TEST_USER, fake_msal, refused_credential, signed_in_as

from csevals import cli, credentials, masking, preflight

NOT_SAVED = "Agent quiz: sign-in: there is no saved sign-in for the agent's test user, or it has expired; "
NOT_SAVED = NOT_SAVED + "run csevals signin"


def on_directline(loaded, auth):
    """Put the quiz agent on Direct Line (in memory), signing in as auth says."""
    agent_settings = loaded["agents"]["quiz"]["settings"]
    agent_settings["connection"] = {"transport": "directline", "token_endpoint": "env:FAQ_TOKEN_ENDPOINT"}
    agent_settings["auth"] = auth


def test_a_ready_project_passes_and_no_chat_is_opened(monkeypatch, tmp_path, capsys):
    loaded, happened = ready_project(monkeypatch, tmp_path)
    assert preflight.preflight(loaded, False) == []
    assert happened["silent"] == [TEST_USER]  # the saved sign-in gave a token

    assert cli.main(["check", str(loaded["folder"]), "--preflight"]) == 0
    assert "Preflight OK" in capsys.readouterr().out  # test_live_run.py runs the live chats after it


def test_variables_not_set_stop_the_run_with_3(monkeypatch, tmp_path, capsys):
    loaded, happened = ready_project(monkeypatch, tmp_path)
    missing = ["COPILOTSTUDIOAGENT__TENANTID", "DATAVERSE_URL", "JUDGE_FOUNDRY_URL"]
    for name in missing:
        monkeypatch.delenv(name)
    # The agent, its side effects and the judge each name a variable; the tenant (named twice) shows once.
    problems = []
    for name in missing:
        problems.append([3, "The environment variable " + name + " is not set."])
    assert preflight.preflight(loaded, False) == problems
    assert happened["silent"] == []  # no sign-in is tried until every variable is set

    monkeypatch.setenv("CSEVALS_LIVE", "1")
    assert cli.main(["run", str(loaded["folder"]), "--live"]) == 3
    assert "JUDGE_FOUNDRY_URL is not set" in capsys.readouterr().out
    assert not (loaded["folder"] / "runs").exists()  # stopped before the run began

    # On a laptop the values come from the project's .env file.
    lines = ""
    for name in missing:
        lines = lines + name + "=" + QUIZ_VALUES[name] + "\n"
    (loaded["folder"] / ".env").write_text(lines, encoding="utf-8")
    assert cli.main(["check", str(loaded["folder"]), "--preflight"]) == 0

    # A sign-in can read a variable by itself, like the judge's Azure Pipelines sign-in SYSTEM_ACCESSTOKEN.
    loaded["settings"]["judges"]["sol"]["auth"] = "azure_pipelines"
    monkeypatch.delenv("SYSTEM_ACCESSTOKEN", raising=False)
    message = "The environment variable SYSTEM_ACCESSTOKEN is not set."
    assert preflight.preflight(loaded, False) == [[3, message]]


def test_a_user_sign_in_that_is_not_saved_gives_3(monkeypatch, tmp_path):
    loaded, happened = ready_project(monkeypatch, tmp_path)
    happened = fake_msal(monkeypatch, [], signed_in_as(TEST_USER))
    assert preflight.preflight(loaded, False) == [[3, NOT_SAVED]]  # nobody there to ask
    assert happened["device_flows"] == 0

    # With a person at the keyboard the sign-in is asked for now, before any worker starts.
    assert preflight.preflight(loaded, True) == []
    assert happened["device_flows"] == 1

    # user_cached is for pipelines: it never asks, even with a person there.
    happened = fake_msal(monkeypatch, [], signed_in_as(TEST_USER))
    loaded["agents"]["quiz"]["settings"]["auth"]["method"] = "user_cached"
    assert preflight.preflight(loaded, True) == [[3, NOT_SAVED]]
    assert happened["device_flows"] == 0


def test_direct_line_problems_give_4_or_3_before_any_conversation(monkeypatch, tmp_path):
    loaded, happened = ready_project(monkeypatch, tmp_path)
    failures = {}
    for number in [1, 2, 3, 4]:
        failures["get token " + str(number)] = 503
    service = fake_service(monkeypatch, {}, failures)
    on_directline(loaded, {"method": "directline_token_endpoint"})
    # The token endpoint failed four times: a transport problem.
    failed = 'Agent quiz: service: the service failed (503): {"error": {"code": "MadeUp"}}'
    assert preflight.preflight(loaded, False) == [[4, failed]]
    assert "post conversations" not in service["calls"]

    # A wrong Direct Line secret is refused: a sign-in problem.
    service = fake_service(monkeypatch, {}, {})
    monkeypatch.setenv("FAQ_DIRECTLINE_SECRET", "wrong-secret")
    on_directline(loaded, {"method": "directline_secret", "secret": "env:FAQ_DIRECTLINE_SECRET"})
    refused = "Agent quiz: sign-in: the agent refused the sign-in (403); sign in again or check its access: "
    assert preflight.preflight(loaded, False) == [[3, refused + '{"error": {"code": "TokenExpired"}}']]
    assert service["calls"] == ["post generate"]


def test_sign_in_cards_that_cant_be_answered_give_3(monkeypatch, tmp_path):
    loaded, happened = ready_project(monkeypatch, tmp_path)
    fake_service(monkeypatch, {}, {})
    on_directline(loaded, {"method": "directline_token_endpoint", "sign_in": "manual"})
    message = "Agent quiz: manual sign-in needs a person at the keyboard and no parallel workers"
    assert preflight.preflight(loaded, False) == [[3, message]]
    assert preflight.preflight(loaded, True) == []

    # SSO needs the test user's saved sign-in (csevals signin); the preflight never asks for it.
    happened = fake_msal(monkeypatch, [], signed_in_as(TEST_USER))
    monkeypatch.setenv("QUIZ_SSO_SCOPE", "api://auth-app-1/sso")
    auth = {"method": "directline_token_endpoint", "sign_in": "sso", "sso_scope": "env:QUIZ_SSO_SCOPE"}
    auth["sso_tenant_id"] = "env:COPILOTSTUDIOAGENT__TENANTID"
    auth["sso_client_id"] = "env:COPILOTSTUDIOAGENT__AGENTAPPID"
    auth["user"] = "env:QUIZ_TEST_USER"
    on_directline(loaded, auth)
    assert preflight.preflight(loaded, True) == [[3, NOT_SAVED]]
    assert happened["device_flows"] == 0


def test_a_live_run_without_a_token_budget_gives_5(monkeypatch, tmp_path):
    loaded, happened = ready_project(monkeypatch, tmp_path)
    del loaded["settings"]["judge"]["max_tokens_per_run"]
    message = "project.toml [judge]: a live run needs max_tokens_per_run, the judge's token budget"
    assert preflight.preflight(loaded, False) == [[5, message]]


def test_a_mistake_in_the_files_gives_2_before_the_preflight(monkeypatch, tmp_path, capsys):
    loaded, happened = ready_project(monkeypatch, tmp_path)
    project_file = loaded["folder"] / "project.toml"
    project_file.write_text(project_file.read_text(encoding="utf-8").replace("schema = 1", "schema = 2"))
    assert cli.main(["check", str(loaded["folder"]), "--preflight"]) == 2
    assert happened["silent"] == []  # the preflight did not start
    assert "project.toml: needs schema = 1" in capsys.readouterr().out


def test_refused_app_dataverse_and_judge_sign_ins_give_3(monkeypatch, tmp_path):
    loaded, happened = ready_project(monkeypatch, tmp_path)
    auth = loaded["agents"]["quiz"]["settings"]["auth"]
    auth["method"] = "app_secret"
    auth["secret"] = "env:QUIZ_APP_SECRET"
    monkeypatch.setenv("QUIZ_APP_SECRET", "made-up-app-secret")
    monkeypatch.setattr(credentials, "credential_for", refused_credential)

    refused = "sign-in: AADSTS7000215: Invalid client secret provided."
    assert preflight.preflight(loaded, False) == [
        [3, "Agent quiz: " + refused],
        [3, "Agent quiz: side effects (Dataverse): " + refused],
        [3, "Judge sol: " + refused],
    ]


def test_a_judge_service_that_refuses_the_sign_in_gives_3(monkeypatch, tmp_path):
    loaded, happened = ready_project(monkeypatch, tmp_path)
    # The judge's service was asked for its models, with the judge's sign-in: a request that uses no tokens.
    assert preflight.preflight(loaded, False) == []
    assert happened["judge_asked"] == [[MODELS, {"Authorization": "Bearer token-1"}]]

    # Entra ID gave a token, but in another tenant than the judge's (the Azure CLI's default account).
    refusal = '{"error": {"code": "BadRequest", "message": "Token tenant does not match resource tenant."}}'
    fake_judge_service(monkeypatch, 400, refusal)
    refused = "Judge sol: sign-in: the judge's service refused the sign-in (400): " + refusal
    assert preflight.preflight(loaded, False) == [[3, refused]]

    # A judge's service that fails, or can't be reached, is a transport problem.
    fake_judge_service(monkeypatch, 503, "Service Unavailable")
    failed = "Judge sol: service: the service failed (503): Service Unavailable"
    assert preflight.preflight(loaded, False) == [[4, failed]]
    fake_judge_service(monkeypatch, None, "")
    unreached = "Judge sol: connection: could not reach the judge's address (project.toml [judges] url)"
    assert preflight.preflight(loaded, False) == [[4, unreached]]


def test_each_judge_signs_in_for_its_own_service(monkeypatch, tmp_path):
    loaded, happened = ready_project(monkeypatch, tmp_path)
    scopes = []

    def credential_for(table):
        def get_token(scope):
            scopes.append(scope)
            return SimpleNamespace(token="token-1")

        return SimpleNamespace(get_token=get_token)

    monkeypatch.setattr(credentials, "credential_for", credential_for)
    assert preflight.preflight(loaded, False) == []
    assert scopes[-1] == "https://ai.azure.com/.default"  # the judge comes last; Dataverse signed in first
    judge = loaded["settings"]["judges"]["sol"]
    judge["provider"] = "azure_openai"
    judge["api_version"] = "2024-10-21"
    assert preflight.preflight(loaded, False) == []
    assert scopes[-1] == "https://cognitiveservices.azure.com/.default"


def test_a_judge_with_an_api_key_sends_it_and_hides_it(monkeypatch, tmp_path):
    loaded, happened = ready_project(monkeypatch, tmp_path)
    monkeypatch.setattr(masking, "HIDDEN_VALUES", [])
    judge = loaded["settings"]["judges"]["sol"]
    judge["auth"] = "api_key"
    judge["api_key"] = "env:JUDGE_KEY"
    monkeypatch.setenv("JUDGE_KEY", "made-up-judge-key")
    asked = fake_judge_service(monkeypatch, 200, "{}")
    assert preflight.preflight(loaded, False) == []
    assert asked == [[MODELS, {"api-key": "made-up-judge-key"}]]
    assert masking.mask_text("made-up-judge-key") == "<secret>"
