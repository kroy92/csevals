"""Before a chat signs in: the token its sign_in steps use (sign_in.chat_sign_in), csevals signin, check and
doctor for sign-in cards. A fake MSAL answers, so nothing reaches Microsoft Entra ID."""

import pytest
from msal_fakes import DEVICE_MESSAGE, TEST_USER, TOKEN, fake_msal, signed_in_as
from quiz_fakes import set_quiz_values
from run_helpers import copy_example

from csevals import cli, masking, project, sign_in, validate_agent, validate_journeys

SCOPE = "api://auth-app-1/sso"
# The quiz example's [auth] lines, and the ones that put its agent on Direct Line with SSO sign-in cards.
USER_AUTH = 'method = "user_device_code"\ntenant_id = "env:COPILOTSTUDIOAGENT__TENANTID"\n'
USER_AUTH = USER_AUTH + 'client_id = "env:COPILOTSTUDIOAGENT__AGENTAPPID"\n'
SSO_AUTH = 'method = "directline_secret"\nsecret = "env:QUIZ_DIRECTLINE_SECRET"\nsign_in = "sso"\n'
SSO_AUTH = SSO_AUTH + 'sso_tenant_id = "env:COPILOTSTUDIOAGENT__TENANTID"\n'
SSO_AUTH = SSO_AUTH + 'sso_client_id = "env:QUIZ_SSO_CLIENT"\nsso_scope = "env:QUIZ_SSO_SCOPE"\n'


def sso_agent():
    """A made-up Direct Line agent whose sign-in cards are answered by SSO."""
    auth = {"method": "directline_secret", "secret": "env:IT_SECRET", "sign_in": "sso"}
    auth["user"] = "env:SIGNIN_USER"
    auth["sso_tenant_id"] = "env:SIGNIN_TENANT"
    auth["sso_client_id"] = "env:SSO_CLIENT"
    auth["sso_scope"] = "env:SSO_SCOPE"
    return {"name": "it", "settings": {"connection": {"transport": "directline"}, "auth": auth}}


def test_a_chat_gets_the_sso_token_from_the_saved_sign_in(monkeypatch, tmp_path):
    happened = fake_msal(monkeypatch, [TEST_USER], signed_in_as(TEST_USER))
    monkeypatch.setenv("SSO_CLIENT", "sso-client-1")
    monkeypatch.setenv("SSO_SCOPE", SCOPE)
    monkeypatch.setattr(masking, "HIDDEN_VALUES", [])
    prepared = sign_in.chat_sign_in(sso_agent(), tmp_path)

    assert prepared == {"mode": "sso", "token": TOKEN, "scope": SCOPE}
    # The test client app (not the agent's own) asked for the Token exchange URL, silently, as the test user.
    assert happened["client_ids"] == ["sso-client-1"]
    assert happened["scopes"] == [[SCOPE]]
    assert happened["silent"] == [TEST_USER]
    assert masking.mask_text(TOKEN) == "<token>"

    # Without a saved sign-in a chat never asks anyone to sign in: csevals signin comes first.
    happened = fake_msal(monkeypatch, [], signed_in_as(TEST_USER))
    with pytest.raises(RuntimeError, match="run csevals signin$"):
        sign_in.chat_sign_in(sso_agent(), tmp_path)
    assert happened["device_flows"] == 0


def test_token_post_and_manual_need_no_saved_sign_in(monkeypatch, tmp_path):
    monkeypatch.setattr(masking, "HIDDEN_VALUES", [])
    monkeypatch.setenv("IT_PROVIDER_TOKEN", "made-up-provider-token")
    auth = {"method": "directline_secret", "sign_in": "token_post", "sso_token": "env:IT_PROVIDER_TOKEN"}
    agent = {"name": "it", "settings": {"connection": {"transport": "directline"}, "auth": auth}}
    prepared = sign_in.chat_sign_in(agent, tmp_path)
    assert prepared == {"mode": "token_post", "token": "made-up-provider-token", "scope": ""}
    assert masking.mask_text("made-up-provider-token") == "<secret>"

    auth["sign_in"] = "manual"
    assert sign_in.chat_sign_in(agent, tmp_path) == {"mode": "manual", "token": "", "scope": ""}


def test_csevals_signin_check_and_doctor_for_an_sso_agent(monkeypatch, tmp_path, capsys):
    happened = fake_msal(monkeypatch, [], signed_in_as(TEST_USER))
    folder = copy_example(tmp_path)
    agent_file = folder / "agents" / "quiz" / "agent.toml"
    text = agent_file.read_text(encoding="utf-8").replace(USER_AUTH, SSO_AUTH)
    agent_file.write_text(text.replace('"agents_sdk"', '"directline"'), encoding="utf-8")
    values = {"COPILOTSTUDIOAGENT__TENANTID": "tenant-1", "QUIZ_SSO_CLIENT": "sso-client-1"}
    values["QUIZ_SSO_SCOPE"] = SCOPE
    values["QUIZ_TEST_USER"] = TEST_USER
    for name in values:
        monkeypatch.setenv(name, values[name])

    assert cli.main(["check", str(folder)]) == 0
    assert cli.main(["signin", str(folder)]) == 0
    printed = capsys.readouterr().out
    assert DEVICE_MESSAGE in printed
    assert "Signed in for agent quiz. csevals run will use this saved sign-in." in printed
    assert happened["client_ids"] == ["sso-client-1"]
    assert happened["scopes"] == [[SCOPE]]  # signed in for the agent's Token exchange URL

    cli.main(["doctor", str(folder)])
    printed = capsys.readouterr().out
    answered = "SSO token exchange with the test user's saved sign-in (csevals signin)"
    assert "  sign-in cards: " + answered in printed
    assert "  QUIZ_SSO_SCOPE: set" in printed
    assert SCOPE not in printed and TEST_USER not in printed


def test_an_agents_sdk_agent_with_sso_signs_in_with_two_apps(monkeypatch, tmp_path):
    # An agent set to "Authenticate manually" sends its sign-in card over the Agents SDK too. Then one entry
    # needs two tokens: its own app's for the chat, and the test client app's for the card.
    set_quiz_values(monkeypatch)
    happened = fake_msal(monkeypatch, [], signed_in_as(TEST_USER))
    folder = copy_example(tmp_path)
    agent_file = folder / "agents" / "quiz" / "agent.toml"
    more = 'sign_in = "sso"\nsso_tenant_id = "env:COPILOTSTUDIOAGENT__TENANTID"\n'
    more = more + 'sso_client_id = "env:QUIZ_SSO_CLIENT"\nsso_scope = "env:QUIZ_SSO_SCOPE"\n'
    text = agent_file.read_text(encoding="utf-8")
    agent_file.write_text(text.replace(USER_AUTH, USER_AUTH + more), encoding="utf-8")
    monkeypatch.setenv("QUIZ_SSO_CLIENT", "sso-client-1")
    monkeypatch.setenv("QUIZ_SSO_SCOPE", SCOPE)

    assert cli.main(["check", str(folder)]) == 0
    assert cli.main(["signin", str(folder)]) == 0
    assert happened["client_ids"] == ["client-1", "sso-client-1"]
    assert happened["scopes"] == [["https://api.powerplatform.com/.default"], [SCOPE]]

    # A chat's sign_in steps get the token for the Token exchange URL from the test client app.
    happened = fake_msal(monkeypatch, [TEST_USER], signed_in_as(TEST_USER))
    agent = project.load_agent(folder / "agents" / "quiz")
    assert sign_in.chat_sign_in(agent, folder)["scope"] == SCOPE
    assert happened["client_ids"] == ["sso-client-1"]


def test_csevals_check_names_what_sign_in_cards_need():
    user = {"method": "user_device_code", "tenant_id": "env:T", "client_id": "env:C", "user": "env:U"}
    user["sign_in"] = "token_post"
    user["sso_token"] = "env:P"
    literal = {"method": "directline_secret", "secret": "env:S", "sign_in": "sso"}
    literal["sso_token"] = "made-up-provider-token"
    no_token = {"method": "directline_secret", "secret": "env:S", "sign_in": "token_post"}
    agents = [
        [{"transport": "directline"}, literal],
        [{"transport": "directline"}, no_token],
        [{"transport": "agents_sdk"}, user],
        [{"transport": "directline", "cloud": "Ex"}, sso_agent()["settings"]["auth"]],
    ]
    problems = []
    for connection, auth in agents:
        settings = {"schema": 1, "connection": connection, "auth": auth}
        validate_agent.check_agent_file({"name": "it", "settings": settings}, problems)
    here = "agents/it/agent.toml [auth]: "
    assert problems == [
        here + "'sso_token' must be written as env:NAME (IDs and secrets stay out of files)",
        here + "sign_in sso needs sso_tenant_id",
        here + "sign_in sso needs sso_client_id",
        here + "sign_in sso needs sso_scope",
        here + "sign_in sso needs user",
        here + "sign_in token_post needs sso_token",
        'agents/it/agent.toml: sign_in = "token_post" needs transport = "directline"',
        here + "cloud Ex needs authority_host, the host users sign in at",
    ]

    # A journey's sign_in step answers cards the way the agent's [auth] sign_in says.
    agent = sso_agent()
    steps = [{"send": "Hi"}, {"sign_in": "manual"}, {"sign_in": "sso"}]
    agent["journeys"] = {"ask": {"schema": 1, "step": steps}}
    problems = []
    validate_journeys.check_journeys(agent, problems)
    step = 'agents/it/journeys/ask.toml step 2: sign_in = "manual" needs [auth] sign_in = "manual"'
    assert problems == [step + " in agent.toml"]
