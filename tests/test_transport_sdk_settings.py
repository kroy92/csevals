"""The Agents SDK transport's settings and problem kinds, and what csevals check says about them."""

import aiohttp
from microsoft_agents.copilotstudio.client import AgentType, PowerPlatformCloud
from sdk_fakes import CONNECTION

from csevals import transport_sdk, validate_agent, validate_journeys


def test_settings_follow_agent_toml(monkeypatch):
    monkeypatch.setenv("SDK_TEST_ENVIRONMENT", "environment-1")
    monkeypatch.setenv("SDK_TEST_SCHEMA", "cr123_helper")
    made = transport_sdk.connection_settings(CONNECTION)
    assert made.environment_id == "environment-1" and made.agent_identifier == "cr123_helper"
    assert made.cloud == PowerPlatformCloud.PROD and made.copilot_agent_type == AgentType.PUBLISHED
    assert made.direct_connect_url is None
    assert transport_sdk.token_scope(CONNECTION) == "https://api.powerplatform.com/.default"

    prebuilt = {"cloud": "Gov", "agent_type": "prebuilt", "environment_id": "e", "schema_name": "s"}
    made = transport_sdk.connection_settings(prebuilt)
    assert made.cloud == PowerPlatformCloud.GOV and made.copilot_agent_type == AgentType.PREBUILT
    assert transport_sdk.token_scope(prebuilt) == "https://api.gov.powerplatform.microsoft.us/.default"


def test_a_connection_string_names_the_agent_on_its_own(monkeypatch):
    url = "https://environment-1.environment.api.powerplatform.com/copilotstudio/dataverse-backed"
    url = url + "/authenticated/bots/cr123_helper/conversations?api-version=2022-03-01-preview"
    monkeypatch.setenv("SDK_TEST_CONNECTION", url)
    made = transport_sdk.connection_settings({"connection_url": "env:SDK_TEST_CONNECTION"})
    assert made.direct_connect_url == url
    assert made.environment_id == "" and made.agent_identifier == ""


def test_problems_have_kinds():
    def kind_of(error):
        return transport_sdk.problem_of(error)[0]

    assert kind_of(aiohttp.ClientError("Error sending request: 401")) == "sign-in"
    assert kind_of(aiohttp.ClientError("Error sending request: 403")) == "sign-in"
    assert kind_of(aiohttp.ClientError("Error sending request: 404")) == "not found"
    assert kind_of(aiohttp.ClientError("Error sending request: 405")) == "not found"
    assert kind_of(aiohttp.ClientError("Error sending request: 429")) == "throttled"
    assert kind_of(aiohttp.ClientError("Error sending request: 502")) == "service"
    assert kind_of(aiohttp.ClientError("Error sending request: 400")) == "refused"
    assert kind_of(aiohttp.ClientConnectionError("Cannot connect to host")) == "connection"
    assert kind_of(TimeoutError()) == "timeout"
    # Finding the agent's address gives an error that carries its status itself.
    assert kind_of(aiohttp.ClientResponseError(None, (), status=403)) == "sign-in"


def problems_of_agent(connection, journeys):
    """The problems csevals check finds in a made-up agent with this connection and these journeys."""
    agent = {"name": "helper", "settings": {"schema": 1, "connection": connection}, "journeys": journeys}
    problems = []
    validate_agent.check_agent_file(agent, problems)
    validate_journeys.check_journeys(agent, problems)
    return problems


def test_csevals_check_knows_what_the_sdk_transport_cannot_do():
    connection = {"transport": "agents_sdk", "cloud": "Other"}
    journey = {"schema": 1, "step": [{"send": "Create a ticket"}, {"wait_for_text": "Ticket created"}]}
    problems = problems_of_agent(connection, {"ticket": journey})
    other = 'agents/helper/agent.toml [connection]: cloud = "Other" needs custom_cloud'
    assert other + ", the host of its Power Platform API" in problems
    wait = 'agents/helper/journeys/ticket.toml step 2: wait_for_text needs transport = "directline"'
    assert wait + " (the Agents SDK can't wait for a reply without sending)" in problems
