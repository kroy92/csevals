"""User sign-in (auth_user.py), against a fake MSAL (msal_fakes.py): nothing reaches Microsoft Entra ID."""

import pytest
from msal_fakes import DEVICE_MESSAGE, TEST_USER, TOKEN, agent_with, fake_msal, signed_in_as

from csevals import auth_user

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
