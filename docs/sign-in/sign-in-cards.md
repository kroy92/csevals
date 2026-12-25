# Agents that show a sign-in card

For an agent set to **Authenticate manually**, tested the way a website's chat meets it: the agent sends a sign-in
card, and someone has to answer it. csevals answers the card with a journey's `sign_in` step, in one of three ways
(`[auth] sign_in`). Over Direct Line, turn on "Require secured access" and use the Direct Line secret
([direct-line.md](direct-line.md)). The agent sends the same card over the Agents SDK too (see the last section).

| `[auth] sign_in` | How the card is answered | Unattended? |
|---|---|---|
| `sso` | The test user's token for the agent's Token exchange URL is sent to the agent (Microsoft Entra ID v2 with single sign-on) | Yes, after `csevals signin` once |
| `token_post` | A token from another OAuth provider, from a secret variable, is posted to the card's own secure address | Yes, if you can get that token |
| `manual` | A person opens the link, signs in and types the code | No: only with a person at the keyboard and no `-n` workers |

## Single sign-on (sso)

1. In Copilot Studio (Settings > Security > Authentication) choose **Authenticate manually** and the service
   provider **Microsoft Entra ID V2 with client secrets**. With "federated credentials" the agent refused every
   token exchange in our tests (it answers 412, "The bot is unable to exchange token"); with client secrets it
   worked over both transports.
2. The agent's own app registration (the one with that client secret) must expose an API with a scope, and that
   scope's address is the agent's **Token exchange URL**.
3. A second app registration, the test client: a public client (Allow public client flows: Yes) with the delegated
   permission to that scope, and admin consent. Add it to the scope's authorised client applications.
4. `csevals signin` saves the test user's sign-in for that scope. csevals sends the token only when the card asks
   for exactly `[auth] sso_scope`; any other card gets no token at all.

## agent.toml and the journey

```toml
[connection]
transport = "directline"
token_endpoint = "env:MY_AGENT_TOKEN_ENDPOINT"
region = "auto"

[auth]
method = "directline_secret"
secret = "env:MY_AGENT_DIRECTLINE_SECRET"
sign_in = "sso"
sso_tenant_id = "env:MY_AGENT_TENANT_ID"
sso_client_id = "env:MY_AGENT_TEST_CLIENT_ID"   # the test client app from step 3
sso_scope = "env:MY_AGENT_TOKEN_EXCHANGE_URL"
user = "env:MY_AGENT_TEST_USER"
```

`token_post` takes `sso_token = "env:..."` instead of the four `sso_` and `user` settings; `manual` takes nothing more.
A journey answers the card with a step whose value is the same as `[auth] sign_in`:

```toml
schema = 1

[[step]]
send = "Am I signed in?"

[[step]]
sign_in = "sso"
expect_text = "Signed in: yes"
```

## Over the Agents SDK

The chat itself is opened as the signed-in test user (`method = "user_device_code"`, [test-user.md](test-user.md)),
and the agent still sends its sign-in card. `sso` and `manual` answer it the same way. `token_post` needs Direct
Line: after the token is posted, csevals reads the agent's answer without sending anything, and the Agents SDK
can't do that.

An SDK entry with `sso` needs two sign-ins of the same test user: one for the chat (the app in `[auth] client_id`)
and one for the Token exchange URL (the test client app in `sso_client_id`). `csevals signin` does both, so it may
show two device codes. Over the SDK a refused exchange comes back as the agent's own answer to the invoke, and
csevals reports its words: "sign-in: the SSO token exchange did not work: the agent answered 412: ...".

Over the SDK the chat is the test user's own account, and the agent remembers that account's sign-in, so its
card comes only in the first chat. Give the step `only_if_asked = true` and it does nothing when there is no
card (over Direct Line every chat is a new user, so the card always comes):

```toml
[[step]]
sign_in = "sso"
only_if_asked = true
```

## Least access

- The test client app has only the delegated permission to the agent's own scope.
- The token from `token_post` is a secret variable; the card's secure address is never saved.
- A validation code typed for `manual` is hidden from everything printed or saved.
