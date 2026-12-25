"""The preflight's azure-identity sign-ins (an app's, Dataverse's and the judge's) and the judge's service,
which must take the judge's sign-in. Fakes answer for all of them, so nothing is called."""

from types import SimpleNamespace

from live_fakes import MODELS, fake_judge_service, refused_credential
from quiz_fakes import ready_project

from csevals import credentials, masking, preflight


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
