"""Read rows from Dataverse with GET requests only: csevals never creates, changes or deletes anything there.

side_effects.py uses it to check what a chat saved. The sign-in is azure-identity (credentials.py), as in the
proof of concept's test_02_answer_key_shuffled.py.
"""

import requests

from csevals import credentials, settings

# Every query goes to this path of the Dataverse Web API.
WEB_API = "/api/data/v9.2/"


def sign_in(table):
    """The Dataverse address from side_effects.toml, and a token to read it."""
    url = settings.get_value(table["url"]).rstrip("/")
    token = credentials.credential_for(table).get_token(url + "/.default")
    return url, token.token


def read_rows(url, token, query):
    """Read rows from a Dataverse table with one GET request. A query looks like "accounts?$top=1"."""
    headers = {"Authorization": "Bearer " + token, "Accept": "application/json"}
    response = requests.get(url + WEB_API + query, headers=headers, timeout=60)
    if response.status_code != 200:
        # The table name is the part of the query before "?". Dataverse's own message says what is wrong.
        message = "Dataverse answered " + str(response.status_code) + " when reading " + query.split("?")[0]
        raise ValueError(message + ": " + response.text[:300])
    return response.json()["value"]
