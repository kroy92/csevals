# Plan (draft 2): a generic, class-12-simple, production-grade test framework for Copilot Studio agents

Status: **draft 2, approved 2026-12-22 (code style updated the same day: class 12 level, no black boxes)** · 2026-12-22 · framework folder: this repository.
The POC in `C:\copilot-evals` is read-only for this work. Nothing there is changed.

## 0. What changed since draft 1

| Draft 1 | Draft 2 |
|---|---|
| Built around the quiz agent | **Generic**: any Copilot Studio agent. The quiz becomes one example project (`examples/quiz`), showing Adaptive Cards. |
| One sign-in pattern (delegated, Agents SDK) | **Every sign-in pattern**: two transports (Agents SDK, Direct Line) × named auth methods (§4.3). |
| Text, cards and planner tools | **Every reply type and built-in feature**: text, Adaptive Cards (all inputs and actions), suggested actions, hero/sign-in/OAuth cards, citations, streaming, handoff, end of conversation, system topics, planner tool events. |
| Folder inside one repo | **Plug-in model**: the framework is an installable package with one command (`csevals`); any project is a folder of TOML/CSV files that can live in its own repo. |
| "Easy Python" | **Deliberately beginner-level**: testers write no Python; framework code follows strict beginner rules (§1.3); async code hidden inside two files. |
| Production topics scattered | **Production checklist** (§11): validation, error codes, retries, budgets, logging with masking, docs, templates, versioning, release pipeline. |
| Library facts from a quick check | **Component reading done first** (§2): agents SDK source, MSAL/azure-identity, Copilot Studio docs, DeepEval source, the local Copilot Studio plugin. |
| Built-in evaluation was something to reuse | **Parity with Copilot Studio's built-in evaluation** (§4.6): every test method, status, generator and export it offers has a `csevals` equivalent, and a parity run compares both on the same cases. |

---

## 1. Goals, rules and decisions

### 1.1 Goals

| # | Goal | Means |
|---|---|---|
| G1 | Test **any** Copilot Studio agent | Published (Dataverse-backed) and prebuilt agents; standard and Microsoft Copilot harness; every Power Platform cloud (public, GCC, GCC High, DoD, China, custom). |
| G2 | Support **every sign-in pattern** | Agents SDK (delegated user or app-only) and Direct Line (anonymous token, secret, SSO token exchange, manual sign-in card). See §4.3. |
| G3 | Handle **every reply type** | Text, Markdown, Adaptive Cards (ChoiceSet, Text, Number, Date, Time, Toggle; Submit, Execute, ShowCard, OpenUrl), suggested actions, hero/thumbnail buttons, OAuth and sign-in cards, citations, streaming, events. |
| G4 | Cover **built-in features** with ready-made checks | System topics (greeting, fallback, escalate/handoff, end of conversation, multiple topics matched, reset, on error, sign-in), generative answers with citations, generative orchestration (tools, connectors, flows, MCP, child and connected agents). |
| G5 | **Plug in any project** in minutes | `pip install csevals` from the approved feed, `csevals new my-tests`, edit TOML/CSV, `csevals check`, `csevals run`. |
| G6 | **Production grade** | §11 checklist. |
| G7 | **Beginner-level code** | §1.3 rules; one job per file; numbered steps; no Python needed to write tests. |
| G8 | **Everything the built-in evaluation can do** | Answer quality, Meaning match, Text match, Exact match, Keyword match, Tool use, Custom labels, Content safety; single-response and conversation sets; Pass/Fail/Invalid/Error; test generation; test chat → test case; per-user runs; languages; export; run comparison. See §4.6. |
| G9 | **What's already built** | Built-in agent features (G4), prebuilt Microsoft agents (`agent_type = "prebuilt"`), the built-in evaluation and the Kit as optional runners, and your existing agents onboarded with `csevals new --detect` and `csevals record`. |

### 1.2 What testers write (no Python)

| File | Holds |
|---|---|
| `project.toml` | Project name, which agents, judge, budgets, report settings. |
| `agents\<agent>\agent.toml` | How to reach the agent: transport, auth method, env-var **names**, cloud, defaults. |
| `agents\<agent>\journeys\*.toml` | Conversation steps: send text, press card choices, fill inputs, click suggested actions, sign in, wait, stop conditions. |
| `agents\<agent>\cases\*.csv` | One row per test: journey or message, expectations (text, cards, tools, citations, built-in topics), judge metrics, repeats, known defect, severity. |
| `agents\<agent>\rubrics.toml` | Judge rubrics (DeepEval ConversationalGEval steps) and built-in DeepEval metrics by name. |
| `agents\<agent>\side_effects.toml` (optional) | Read-only Dataverse checks after a run. |
| `agents\<agent>\checks.py` (optional, the only Python) | Extra checks as plain functions, named in the CSV as `custom:function_name`. |

### 1.3 Class 12 code, written like a person (in `AGENTS.md`; updated 2026-12-22 at your request)

Every file must look like a class 12 (CBSE) student wrote it by hand, and that student must be able to explain every line.
"No black box" means: **no code that looks like only an AI would write it.** The model is the POC's `agent_chat.py` and
`test_02_answer_key_shuffled.py`.

- Short one-line docstrings; comments only where a person would add one (why, or a step that isn't obvious); numbered
  steps only in functions long enough to need them.
- The plain version first: no code "just in case" (extra checks, wrappers, layers, options, error classes nobody asked for).
- Plain `for` loops, `if` statements, lists, dictionaries and files. Join strings with `+`; counters as `count = count + 1`.
  Records (a case, a turn, a result) are plain dictionaries. About 150 lines per file at most.
- **Avoid**: type hints, list comprehensions, lambdas, hand-written generators, decorators, clever one-liners, generic
  names (`process`, `handle`, `manager`, `utils`), extra classes and design patterns. The only classes are the ones a
  library needs (DeepEval judge and metric classes).
- `async` code only inside the Agents SDK transport file, with a short comment that explains it.
- No secrets, tokens or IDs in output.
- Tests are written in the same plain style; run `csevals selftest` after every change.

### 1.3b Judges must be explainable too

- Every pass or fail carries a reason a student can read: which check, what was expected, what was found.
- Plain-code checks come first. An AI judge is used only where a rule cannot decide (meaning, quality, tone).
- A judge's instructions live in the project's `rubrics.toml`. DeepEval's built-in metrics keep theirs inside the
  library, so they are off by default and labelled "library metric" when used (the quiz comparison in C1 uses four).
- Every judge call is saved (`runs\<id>\private\judge_calls\`) with the exact question and answer, and the report links
  each score to it. Each metric states its scoring rule in plain words.

### 1.4 Decisions

| # | Decision | Why |
|---|---|---|
| K1 | The `csevals` command runs **pytest** underneath (`pytest.main`), with DeepEval's auto-loaded pytest plugin off (`-p no:deepeval`). One DeepEval `evaluate()` per conversation. | Markers, `-n` parallel, xfail(strict), JUnit and selection come from pytest; testers never touch it. |
| K2 | ✔ TOML for config, journeys, rubrics, side effects; CSV for cases (UTF-8, Excel-friendly, BOM accepted). | Confirmed by you. `tomllib` is built into Python 3.13. |
| K3 | **Two transports, one activity shape**: Agents SDK (`CopilotClient`) and Direct Line 3.0 (REST with `requests`) both hand back activities as **plain dictionaries in the shape the agent sends them** (the SDK transport converts its `Activity` objects once), so cards, journeys, traces and checks are written once. A third, `replay`, plays back recordings for offline tests. Contract tests check every recorded activity against the SDK's `Activity` model. (Changed in A4 from "Activity objects": dictionaries are easier for a student to read, save and mask.) | Covers every channel an automated client can use. |
| K4 | **Auth methods are named in `agent.toml`**; secrets come only from environment variables (local `.env`, Azure Pipelines secret variables or Key Vault-linked variable groups, workload identity). The framework never stores a secret. | Same config works on a laptop and in CI. |
| K5 | ✔ Triage: score < 1.0 → needs review; < 1.0 + critical phrase → likely defect → fails a `critical` case. | Confirmed by you. |
| K6 | ✔ Azure DevOps: framework repo + pipelines (tests, build, publish), plus **pipeline templates** consumer projects include. | Confirmed by you. |
| K7 | ✔ First live step reproduces the POC result for the quiz example and compares with the saved 19 Nov run. | Confirmed by you. |
| K8 | Packaging: `pyproject.toml`, import name `csevals` (name can change), console command `csevals`, wheel published to the approved feed, semantic versions, `CHANGELOG.md`. | Projects pin a framework version. |
| K9 | One extension point only: optional `checks.py` per agent with plain functions, called by name from the CSV. No plugin discovery. | Easy to read; enough for project-specific rules. |
| K10 | Copilot Studio's **built-in evaluation** and the **Copilot Agent Kit** stay first choice where they fit (§10.2); `csevals` can start a built-in evaluation and fold its results into the same report. | Reuse before building. |
| K11 | ✔ Code style = class 12 (CBSE) level, written like a person and explainable line by line; no code that only an AI would write (§1.3); no type hints, comprehensions, lambdas, decorators or dataclasses; plain dictionaries for records. Judges explainable too (§1.3b). | Your instruction of 2026-12-22 (replaces the earlier "brief's rules" choice). |
| K12 | ✔ "What's already built in" means all four of G9, **plus parity with every capability of the built-in evaluation** (G8, §4.6). | Your answer. |
| K13 | ✔ Test agents: small agents per sign-in pattern in a test environment, **created by you** from a checklist I write (step D0; Copilot Studio tooling here can't create agents from scratch). Until they exist, those patterns are built and tested offline with recordings and fakes; the quiz stays the only live proof. | My recommendation, as you asked. |
| K14 | ✔ Development-only packages: `coverage`, `ruff`, `twine`, pinned from the approved feed in a `dev` extra; never installed for projects. | Your choice. |

---

## 2. Component notes (reading done 2026-12-22, before any implementation)

### 2.1 Microsoft 365 Agents SDK, Copilot Studio client 1.9.0 (source read in the POC venv)

| Topic | Fact | Source |
|---|---|---|
| Packages | `microsoft-agents-copilotstudio-client 1.9.0` → `hosting-core 1.9.0` → `activity 1.9.0` (pydantic models) + aiohttp. No MSAL helper package is installed; the client only takes a ready token string and never refreshes it. | `*.dist-info/METADATA`; `copilot_client.py:37-43` |
| Settings | `ConnectionSettings(environment_id, agent_identifier, cloud=Prod, copilot_agent_type=PUBLISHED, custom_power_platform_cloud, client_session_settings, direct_connect_url, use_experimental_endpoint, enable_diagnostics)`; `populate_from_environment()` reads `ENVIRONMENT_ID`, `AGENT_IDENTIFIER`, `CLOUD`, `COPILOT_AGENT_TYPE`, `CUSTOM_POWER_PLATFORM_CLOUD`, `DIRECT_CONNECT_URL`. `client_session_settings` is passed to aiohttp (timeouts, proxy). | `connection_settings.py:18-135` |
| Agent types | `published` → path `dataverse-backed`; `prebuilt` → path `prebuilt`. URL: `https://<env>.environment.<api host>/copilotstudio/<type>/authenticated/bots/<schema>/conversations[/<id>]?api-version=2022-03-01-preview`. | `agent_type.py`; `power_platform_environment.py:18,205-241` |
| Discovery | For published agents without a direct URL, the client first GETs `/copilotstudio/agents/<schema>/conversation-endpoints` and validates the returned URLs (https, same environment host). | `_conversation_endpoint_discovery.py:16-106`; `copilot_client.py:51-131` |
| Clouds | Prod, FirstRelease, Gov, GovFR, High, DoD, Mooncake, Ex, Rx, Other (custom host), plus internal test clouds. Token scope = `https://<api host>/.default` (Prod: `https://api.powerplatform.com/.default`). | `power_platform_cloud.py`; `power_platform_environment.py:99-179,333-355` |
| Connection string | `direct_connect_url` (the agent's app connection string) overrides environment and schema; the token audience is decoded from its host. | `power_platform_environment.py:89-96,153-179` |
| Calls | `start_conversation(emit_start_conversation_event)`, `start_conversation_with_request(StartRequest(locale=...))`, `ask_question(text, conversation_id)`, `send_activity(activity)`, `execute(conversation_id, activity)`; all are async generators over server-sent events. | `copilot_client.py:201-326`; `start_request.py` |
| Gotchas | The discovered URL is written back into the **shared** settings object (so each chat gets its own settings). A non-200 reply raises `aiohttp.ClientError("Error sending request: <status>")` with no status object. Discovery errors are codes -65007 to -65011. | `copilot_client.py:72,155-159`; `errors/error_resources.py` |
| Activity types | message, typing, event, invoke, endOfConversation, handoff, trace, conversationUpdate, and more. | `activity/activity_types.py` |
| Cards and buttons | Content types: adaptive, hero, thumbnail, oauth, signin, receipt, error (`application/vnd.microsoft.error`). Button types: imBack, postBack, messageBack, openUrl, signin, and more. `SuggestedActions(actions=[CardAction])`. | `activity/content_types.py`; `action_types.py`; `suggested_actions.py`; `card_action.py` |
| Citations | Entity type `https://schema.org/Message` (`AIEntity`) with `citation[]`; each `ClientCitation.appearance` has name, url, abstract, text. | `activity/entity/ai_entity.py:91-118`; `entity_types.py` |
| Streaming | Entity type `streaminfo` (`stream_type`, `stream_sequence`, `stream_id`) on typing/message activities. | `activity/entity/stream_info.py` |
| Sign-in cards | `OAuthCard(connection_name, buttons, token_exchange_resource(id, uri, provider_id))`; SSO answer = invoke `signin/tokenExchange` with `TokenExchangeInvokeRequest(id, connection_name, token)`; token event name `tokens/response`. | `oauth_card.py`; `token_exchange_*.py`; `sign_in_constants.py` |
| Planner events | `DynamicPlanReceived`, `DynamicPlanStepTriggered`, `DynamicPlanStepBindUpdate` (arguments), `DynamicPlanStepFinished` (state, executionTime, displayedCost); a step can finish many turns after it started (14 turns in the sample). | POC `learn\lesson_03_output.json` |

### 2.2 Identity libraries (source read in the POC venv)

| Library | Flows available | Source |
|---|---|---|
| MSAL 1.39 | Public client: device code, interactive browser (the Windows broker needs `pymsalruntime`, not installed), silent from cache, refresh token. Username/password is marked deprecated for public clients and warns. Confidential client: client credentials (secret, certificate, assertion), on-behalf-of. `ManagedIdentityClient`. `get_accounts(username=...)` picks an account. | `msal/application.py:1392,1558,2016-2060,2147-2266,2567,2607-2721`; `msal/managed_identity.py:139` |
| msal-extensions 1.3.1 | Encrypted token cache: DPAPI on Windows (bound to the Windows account), keyring on macOS, libsecret on Linux. | POC `agent_chat.py` usage |
| azure-identity 1.27 | AzureCli, **AzurePipelines** (workload identity federation: `tenant_id`, `client_id`, `service_connection_id`, `system_access_token`), Certificate, ClientAssertion, ClientSecret, Default, DeviceCode, Environment, InteractiveBrowser, ManagedIdentity, OnBehalfOf, WorkloadIdentity; `get_bearer_token_provider`. | `azure/identity/__init__.py`; Microsoft Learn *AzurePipelinesCredential* (read 2026-12-22) |

### 2.3 Copilot Studio (Microsoft Learn, read 2026-12-22)

Paths are under `learn.microsoft.com/microsoft-copilot-studio/` unless they start with `azure/`.

| Topic | Fact | Source |
|---|---|---|
| Sign-in settings | No authentication; Authenticate with Microsoft (default for new agents); Authenticate manually (Entra ID v2 with federated credentials, certificates or client secrets; Entra ID v1; generic OAuth 2). Changes apply after publishing. Admin policy can forbid a method. | `configuration-end-user-authentication`; `publication-fundamentals-publish-channels`; `power-platform/admin/security/configure-authentication-controls-for-agents` |
| Who can call which | No auth → Direct Line (token endpoint, or secret when secured access is on). Authenticate with Microsoft → Agents SDK delegated (and MCP/A2A channels, preview, on the Microsoft Copilot harness); no Direct Line path documented. Manual auth (Entra) → Direct Line with a sign-in card **or** Agents SDK delegated. Direct Line credentials don't work with the SDK. | `configure-web-security`; `agents-experience/integrate-copilot-studio-web-native-apps`; `agents-experience/publication-channels-mcp-agent-to-agent` |
| Manual sign-in | OAuth card; validation code depends on channel; needs `token.botframework.com` (regional: unitedstates., europe., india.). "Require users to sign in" adds a read-only Sign in topic; failure goes to Escalate. | `configuration-end-user-authentication`; `advanced-end-user-authentication`; `requirements-quotas` |
| SSO (Entra) | Separate app registrations for the agent's auth app and the client app; Token exchange URL `api://<auth app id>/<scope>`. The client answers an OAuth card that has `tokenExchangeResource` with invoke `signin/tokenExchange` `{id, connectionName, token}`; the token audience must equal the resource `uri`; 200 = card suppressed. The first user sign-in is interactive; documented SSO channels: custom website, Teams, SharePoint, Omnichannel. | `configure-sso`; `azure/bot-service/bot-builder-concept-sso` |
| SSO (generic OAuth) | Intercept the `application/vnd.microsoft.card.oauth` card and POST `{"token": ...}` to `content.tokenPostResource.sasUrl`. | `configure-sso-3p` |
| Validation codes | Bot Service replaced validation codes with same-browser checks on trusted origins, so a pasted code may not work for a custom client. | `azure/bot-service/rest-api/bot-framework-rest-direct-line-3-0-authentication` |
| Direct Line token endpoint | Copy it from Channels > Native app (called Mobile app until 2026; in some trial tenants it is premium and offers only a trial, and then the address is written from its fixed pattern, see `docs\test-agents.md` wave 1); GET returns `token`, `expires_in`, `conversationId`. Docs say not to build it from the agent id. The official canvas sample also calls `<env>/powervirtualagents/regionalchannelsettings` and uses `channelUrlsById.directline`. | `publication-connect-bot-to-custom-application`; `customize-default-canvas` |
| Direct Line secrets | Two swappable secrets; never expire; `POST /v3/directline/tokens/generate` (secret as bearer) → one-conversation token (example 1800 s); `POST /tokens/refresh` repeatable; a server-side client may send the secret directly. Secured access takes up to 2 h to switch. | `configure-web-security`; `azure/.../bot-framework-rest-direct-line-3-0-authentication` |
| Direct Line regions | `directline`, `europe.directline`, `india.directline.botframework.com`; the global host for a regional agent can fail with 403. | `azure/.../bot-framework-rest-direct-line-3-0-api-reference` |
| Direct Line conversation | `POST /v3/directline/conversations`; send event `startConversation` to get the greeting (sample adds `channelData.postBack: true`); language from `locale`. `from.id` set by the client; a user id inside a token must start with `dl_`. Seen live on 2026-12-24 with a token endpoint's token: the conversation lists the client's own activities from another id (the token's user, a GUID), so csevals knows its own activities by the ids their POSTs got back. | `publication-connect-bot-to-custom-application`; `multilingual`; `azure/.../authentication` |
| Direct Line receiving | Polling gets no `typing` activities (WebSocket only), never `conversationUpdate`; dedupe by activity id; avoid sustained polling faster than once a second. Limits: 256K characters per activity, 4 MB payload; 403 `TokenExpired`; 502 = bot error; 429 with `Retry-After`. | `azure/.../bot-framework-rest-direct-line-3-0-receive-activities`; `azure/bot-service/bot-service-resources-faq-general` |
| Agents SDK | Connection string from Channels > App (Microsoft 365 Agents SDK) → `DirectConnectUrl` (don't edit it or drop `/authenticated/`). Needs the delegated or application `CopilotStudio.Copilots.Invoke`, same-tenant app, published agent, caller with access; errors 401/403/404/405. `turn.complete` events are protocol signals, not chat text. Prebuilt = "System PreBuilt Copilot" (.NET docs); which agents those are is not documented. | `agents-experience/integrate-copilot-studio-web-native-apps`; `dotnet/api/microsoft.agents.copilotstudio.client.discovery.agenttype` |
| Harnesses | Standard; Microsoft Copilot (formerly "GitHub Copilot harness"): no manual auth, hooks instead of topics, no native-app Direct Line, MCP/A2A preview, turns ≤ 90 min, ≤ 200 tool calls per turn, 120 s per tool call, 100-message history; Customer Conversation: own channels (demo site, web chat, Teams Phone, D365 Contact Center, Genesys); its client API is not documented. | `harnesses-overview`; `agents-experience/overview`; `agents-experience/runtime-limits`; `agents-experience/publication-channels-overview-customer-conversation` |
| System topics | Conversation Start, Conversational boosting, End of Conversation, Escalate, Fallback, Multiple Topics Matched, On Error (reply carries an error code, conversation id and time), Reset Conversation (clears variables, switches to the latest published version), Sign in. The Microsoft Copilot channel has no Conversation Start, handoff or `Action.Execute`. | `authoring-system-topics`; `publication-add-bot-to-microsoft-teams` |
| Handoff | Event `handoff.initiate` with context in `value`, the transcript as an attachment and `va_*` variables (`va_LastTopic`, `va_AgentMessage`, …); Direct Line only. | `configure-generic-handoff`; `advanced-hand-off` |
| Adaptive Cards | Schema up to 1.6; Web Chat has no `Action.Execute`; Teams 1.5; put identifying data in each Submit action. Connection cards use `Action.OpenUrlDialog` and resume with a postback carrying `replyToId` (preview). CSAT survey is a card on websites. | `adaptive-cards-overview`; `customize-default-canvas` |
| Quick replies | Send message, open URL, call, hidden message; some channels drop them. | `authoring-send-message` |
| Client tools | Arrive as event activities; the client answers with an event carrying `replyToId`. | `authoring-send-event-activities` |
| Not documented | `DynamicPlan*` events (we have recorded samples from the POC) and the wire shape of citations (the SDK models them as `AIEntity`); both are confirmed from recordings in D1–D3. | — |
| Transcripts (Dataverse) | Table `conversationtranscript`; a row appears **after 30 minutes of inactivity**; `content` holds the activity JSON, `name` = conversationId_botId; SharePoint answers redacted; 30-day bulk delete by default; **not written in developer environments** or Dataverse for Teams; test-chat sessions are recorded; reading needs the Bot Transcript Viewer role. Value types include `CSATSurveyResponse`, `IntentRecognition`, `DialogRedirect`, `SessionInfo`; enhanced transcripts add `nodeTraceData`. | `analytics-transcripts-powerapps`; `admin-transcript-controls`; `guidance/sec-gov-phase3` |
| Application Insights | Standard harness, per agent (Settings > Advanced): `customEvents` `BotMessageReceived`, `BotMessageSend`, `TopicStart`, `TopicEnd`, `Action`, `GenerativeAnswers`, `TopicAction`; `designMode` marks test traffic. Environment-level telemetry is preview. | `advanced-bot-framework-composer-capture-telemetry`; `advanced-environment-level-agent-telemetry` |
| Quotas | Per environment: 8,000 messages per minute; generative AI **10 RPM / 200 RPH on trial and developer environments**, up to 100 RPM / 2,000 RPH pay-as-you-go; 250,000 Power Platform requests per tenant per day. Throttling codes `GenAISearchandSummarizeRateLimitReached`, `GenAIToolPlannerRateLimitReached`, `OpenAIRateLimitReached`; over capacity the agent says it "has reached its usage limit". | `requirements-quotas`; `troubleshoot/power-platform/copilot-studio/licensing/throttling-errors-agents` |
| Billing of tests | Test traffic is real traffic; Microsoft advises against synthetic load tests. Microsoft Copilot harness bills tests and evaluations; the standard test chat is free. Rates: classic answer 1 credit, generative answer 2, agent action 5, tenant graph grounding 10. | `guidance/conversational-agents-performance-testing-direct-line`; `agents-experience/billing-credit-overview`; `requirements-messages-management` |

### 2.4 DeepEval 4.3.1 (source read in the POC venv)

Paths are under `deepeval\` in the POC venv's site-packages.

| Topic | Fact | Source | What we do |
|---|---|---|---|
| Multi-turn metrics | TurnRelevancy, ConversationCompleteness, KnowledgeRetention, RoleAdherence (needs `chatbot_role`), TopicAdherence (needs `relevant_topics`), GoalAccuracy (infers the goal from user messages), ToolUse (needs `available_tools`; judge scores tool choice and arguments), ConversationalGEval (params CONTENT, ROLE, TOOLS_CALLED, RETRIEVAL_CONTEXT, METADATA, TAGS, SCENARIO, EXPECTED_OUTCOME), ConversationalDAG; per-turn metrics slide a window (default 10) over user→assistant pairs. | `metrics/*/`; `metrics/utils/turns.py:52-89`; `metrics/g_eval/utils.py:65-75` | `rubrics.toml` can name any of them; agent-level `relevant_topics` and `available_tools` (from the planner's `toolDefinitions`) are filled in automatically. |
| Knowledge metrics | TurnFaithfulness, TurnContextualRelevancy, TurnContextualPrecision/Recall use `Turn.retrieval_context`; single-turn CitationFaithfulness (`deepeval.metrics.community`) checks `[N]` markers against numbered passages (threshold 1.0). | `metrics/turn_faithfulness/…`; `metrics/community/citation_faithfulness/…:35-91` | Citations from the trace become `retrieval_context`, so knowledge agents get grounding scores. |
| Deterministic metrics | ExactMatch, PatternMatch (`re.fullmatch`), ToolPermission (allow/deny), JsonCorrectness (pydantic); ToolCorrectness is deterministic unless `available_tools` is given. Several still build a judge at construction and default to OpenAI, which fails without a key. | `metrics/exact_match`, `pattern_match`, `tool_permission`; `metrics/utils/models.py:230-231` | Our own code checks cover these; when a DeepEval metric is used, our judge is always passed in. |
| What the judge sees | `Turn.metadata` is never sent to the judge; card text must be in `content`. Turn role must be `user` or `assistant`. | `metrics/utils/turns.py:33-40` | Cards are rendered into readable text plus the card JSON in `content` (as the POC does). |
| Judge models | Built-in: OpenAI, **AzureOpenAI (accepts `azure_ad_token_provider`, so keyless)**, Anthropic (API key only), Gemini, Bedrock, Ollama, LiteLLM and others. Built-in models report cost only when prices are known; custom judges always report cost `None`. | `models/llms/azure_model.py:43-59,115-141`; `models/llms/anthropic_model.py:68-93`; `metrics/utils/test_case.py:261-264` | Judge providers: `foundry_claude`, `foundry_gpt` (ours, from the POC) and `azure_openai` (DeepEval's, keyless); our ledger counts tokens for all of them. |
| Datasets | `ConversationalGolden(scenario, expected_outcome, turns, persona, additional_metadata, expectations, name)`; CSV/JSON loaders ignore unknown columns; goldens use `additional_metadata`, test cases use `metadata`. | `dataset/dataset.py:499-954`; `dataset/golden.py:181-350` | Our CSV stays the source; cases convert to goldens only for the simulator. |
| Simulated users | `ConversationSimulator(model_callback, stopping_controller, simulator_model, max_concurrent=5)`; `simulate(goldens, max_user_simulations=10)` → test cases. The callback (sync or async) gets `input`, `turns`, `thread_id` and must return a `Turn`; output has no `chatbot_role`. | `simulator/conversation_simulator.py:232-588`; `simulator/controller/controller.py` | F3: callback = one turn through our transport; we set `chatbot_role` afterwards. |
| Files it writes | Always `.latest_run_full.json`, plus `.deepeval-cache.json`, `.latest_test_run.json`, temp files, in `DEEPEVAL_CACHE_FOLDER` (default `.deepeval` in the current folder); `test_run_<time>.json` in `results_folder`. `DEEPEVAL_FILE_SYSTEM=READ_ONLY` stops some writes but not all. | `evaluate/local_store.py:53-140`; `test_run/test_run.py:49-61,1249-1253`; `constants.py:6` | `DEEPEVAL_CACHE_FOLDER` and `results_folder` point into `runs\<id>\private\deepeval\`. |
| Privacy switches | Telemetry is **on by default** (PostHog) and writes `~/.deepeval/`; results upload to Confident AI only if `CONFIDENT_API_KEY` is set; DeepEval loads `.env` files itself unless `DEEPEVAL_DISABLE_DOTENV=1`. Quiet set: `DEEPEVAL_TELEMETRY_OPT_OUT=1`, `CONFIDENT_TRACING_ENABLED=NO`, `CONFIDENT_TRACE_VERBOSE=0`, `DEEPEVAL_NO_INSPECT_PROMPT=1`, `DEEPEVAL_DISABLE_DOTENV=1`. | `telemetry/client.py:25-130`; `test_run/test_run.py:1244-1248`; `config/settings.py:257-269,983-985` | `settings.py` sets the quiet set before importing DeepEval; preflight **refuses to run** if `CONFIDENT_API_KEY` is set. |
| Annotation | Human annotations go only to Confident AI; nothing works offline. | `annotation/annotation.py:7-41` | Our `calibrate.py` keeps human grades in a local CSV. |
| pytest plugin | In plain pytest it only adds `--identifier`, starts telemetry and prints a teardown line; it never saves a run. | `plugins/plugin.py:20-128` | `-p no:deepeval`. |
| Removed or not useful | Red teaming has moved to the separate DeepTeam package (not installed). Tracing (`@observe`) can't see inside a remote agent. The synthesizer can draft goldens from scenarios with our judge; from documents it also needs an embedding model and chromadb (not installed). | `red_teaming/README.md`; `tracing/tracing.py:1408-1467`; `synthesizer/config.py:54-73` | Not used; synthesizer drafting is a possible later extra. |
| 4.x renames | `SingleTurnParams` / `MultiTurnParams` (old names warn); `OpenAIModel` (was `GPTModel`); goldens use `persona`; simulator uses `stopping_controller`; Bias, Toxicity, Hallucination and Misuse now score 1 = pass; `evaluate()` needs at least one non-flaky metric with a threshold. | `test_case/__init__.py:56-71`; `metrics/utils/metrics.py:15-44` | Our wrappers use the 4.x names only. |

### 2.5 The local Copilot Studio plugin (patterns worth reusing)

Read-only, from the Copilot Studio plugin's skills (version 1.0.11) (Microsoft Copilot Studio CAT team; marked experimental, Node.js). Nothing was run.

| Topic | What the plugin does | Source | What we take |
|---|---|---|---|
| Detect the sign-in mode | `GET <dataverse>/api/data/v9.2/bots(<id>)?$select=authenticationmode,schemaname,name`: **1** = No authentication → Direct Line, **3** = Authenticate manually → Direct Line, **2** = Authenticate with Microsoft → Agents SDK. | `scripts/src/chat-with-agent.js:184-208` | `csevals new --detect` and `csevals doctor` suggest the transport and sign-in method. |
| Direct Line token endpoint | `https://<env prefix>.<last 2>.environment.api.powerplatform.com/powervirtualagents/botsbyschema/<schema>/directline/token?api-version=2022-03-01-preview` (plain GET, no auth). | `chat-with-agent.js:199-202`; `shared-utils.js:56-61` | Same host rule as the SDK (§2.1), so `agent.toml` needs only environment + schema. |
| Regional Direct Line host | `GET <origin>/powervirtualagents/regionalchannelsettings?api-version=2022-03-01-preview` → `channelUrlsById.directline`; default `https://directline.botframework.com`. | `shared-utils.js:63-80` | `region = "auto"` uses this lookup. |
| Direct Line conversation | `POST /v3/directline/conversations` → event `startConversation` → message → poll `GET …/activities?watermark=` every 1 s; a turn ends after 30 s of silence or on `endOfConversation`. Secret used directly as bearer. No retries; any non-2xx stops. | `shared-utils.js:86-233`; `chat-with-agent.js:219-333` | Reuse the flow; improve turn end (reply-to our activity + short quiet time), add retries on GETs and token refresh. |
| Sign-in cards | Detects signin/oauth cards; asks a person for the validation code, or returns `signin_required`. No SSO token exchange. | `shared-utils.js:121-138,198-223` | Our `manual` mode; SSO is ours to add (§2.3). |
| Adaptive Cards | Returned raw; card submits are not supported. | `skills/chat-directline/SKILL.md:46-49` | Ours (`cards.py`, journeys). |
| Agents SDK chat | Node SDK, `cloud` hard-coded to Prod; scope `https://api.powerplatform.com/.default`; silent then browser sign-in. | `chat-with-agent.js:343-408` | Ours supports every cloud. |
| App registration checklist | Redirect URI `http://localhost` (mobile and desktop); "Allow public client flows" = Yes; delegated Power Platform API permissions `CopilotStudio.Copilots.Invoke` (chat) and `CopilotStudio.MakerOperations.Read/ReadWrite` (evaluation API); admin consent; same tenant as the agent. Errors seen: 403 InsufficientDelegatedPermissions, AADSTS700016, AADSTS7000218. | `skills/test-auth/SKILL.md:37-43,77-85` | Goes into `docs\auth.md` and `csevals doctor` hints. |
| Built-in evaluation API | Base `…/environments/<env>/bots/<id>/api/makerevaluation`, `api-version=2024-10-01`. Start: `POST /testsets/<id>/run` with `{runOnPublishedBot (default false = draft), evaluationRunName, mcsConnectionId}`. Poll `GET /testruns/<runId>` every 15–30 s until Completed, Failed, Abandoned or Cancelled; results in `testCasesResults[]` (GeneralQuality: relevance, completeness, groundedness, abstention; ExactMatch: score; CapabilityUse: missingInvocationSteps). 409 = a run is already in progress; 429 = run limit (the plugin says 20 per agent per 24 h). Works on drafts. | `scripts/src/eval-api.js:214-395`; `skills/run-eval/SKILL.md:62-83` | `csevals builtin-eval` (D9). |
| Evaluation CSV formats | Import: `"question","expectedResponse"`, ≤ 100 questions × 1,000 characters, method not settable on import. Export: `question, expectedResponse, actualResponse, testMethodType_N, result_N, passingScore_N, explanation_N`; `GenAIToolPlannerRateLimitReached` is a transient error. | `skills/create-eval-set/SKILL.md:44,77-84`; `skills/analyze-evals/SKILL.md:21-43` | Export of single-turn cases; import of exported results into our report. |
| Copilot Studio Kit runner | Dataverse: create `cat_copilottestruns`, call `cat_RunCopilotTests`, poll `cat_generatedanswersanalysiscode` (3 complete, 6 error), read `cat_copilottestresults`. Needs a published agent. | `tests/run-tests.js:97-327` | Optional Kit adapter (F4). |
| Publish and wait | `POST bots(<id>)/Microsoft.Dynamics.CRM.PvaPublish`, poll `publishedon` every 10 s (≤ 5 min). | `scripts/src/manage-agent.js:1133-1222` | Optional "publish, then test" step in consumer pipelines. |
| Agent folder settings | A cloned agent (`agent.mcs.yml`) has `.mcs/conn.json` (environment, tenant, Dataverse URL, agent id) and `settings.mcs.yml` (schema name). | `chat-with-agent.js:108-161` | `csevals new --from-agent <cloned folder>` fills a local `.env` (IDs never go into `agent.toml`). |

---

## 3. Inventory: POC → framework

| POC item | Verdict | New home | Why |
|---|---|---|---|
| `eval_settings.py` | Refactor | `csevals\settings.py` + each agent's `agent.toml` | Values become `env:NAME` references per agent; the core loads `.env` once and sets DeepEval privacy switches. |
| `agent_chat.get_token` | Refactor | `csevals\auth_user.py` | One of several sign-in methods; picks the named test user (not `accounts[0]`); cache per project, agent and user; never prints MSAL results. |
| `collect`, `send_text`, `press_button` | Keep | `csevals\transport_sdk.py` | Proven; wrapped in plain synchronous functions with timings and error kinds. |
| `get_card`, `get_text`, `find_choice`, `find_answer_box`, `pick_answer` | Refactor | `csevals\cards.py`, `journeys.py` | Generic for every Adaptive Card input and action; whole-card search instead of `card["body"][1]`. |
| `get_tools_called`, `record_replies` | Refactor | `csevals\trace.py` | Adds arguments, outcome, citations, streaming, handoff and end-of-conversation events. |
| `talk_to_agent` | Retire | `examples\quiz\agents\quiz\journeys\take_quiz.toml` | The quiz journey becomes data in an example project. |
| `quiz_dataset.json` | Move | `examples\quiz\agents\quiz\cases\sessions.csv` | Same 3 plans and text. |
| `quiz_metrics` (2 rubrics, PASS_MARK) | Move unchanged | `examples\quiz\agents\quiz\rubrics.toml` | Word for word; parity test. |
| `quiz_metrics.make_metrics` | Refactor | `csevals\metrics.py` | Builds any agent's metrics from its rubric file. |
| `ExpectedToolsMetric` | Keep | `csevals\metrics.py` | Same name, scores and reasons. |
| `foundry_judge.py` | Keep | `csevals\judges.py` | Same judges plus token ledger, preflight and more auth options. |
| `test_01…` (role, transcripts, main test) | Refactor / retire | `agent.toml`, `csevals\project.py`, `csevals\pytest_cases.py` | One generic test for every project. |
| `test_02…` (Dataverse checks) | Refactor | `csevals\dataverse.py`, `side_effects.py` + the quiz's `side_effects.toml` | Generic GET-only checks described in data. |
| `make_report.py` | Refactor | `csevals\report.py` | Per run, per rubric, trend. |
| `requirements.txt` | Replace | `pyproject.toml` + `requirements.lock.txt` | Installable package with pinned versions. |
| `pytest.ini`, `.vscode\settings.json`, `AGENTS.md` | Replace | new files | Offline by default; beginner rules. |
| `extras\test_conversational_eval_unit.py` + `quiz_test_cases.json` | Refactor | `tests\` + masked fixtures | Keep its ~95 scenarios against the new modules. |
| `extras\judge_benchmark*.py` | Refactor | `csevals\calibrate.py` | Rescore saved chats; compare with human grades. |
| Other `extras\*`, `learn\*`, `docs\*` | Stay in POC | — | Teaching material and one-off probes. `lesson_03_output.json` and `planner_events_full.json` are copied (masked) as contract samples. |
| `docs\_build\previews\*` (CSV cases, graders, xfail, report by rubric) | Refactor | `csevals\checks_*.py`, `report.py`, cases CSV | Their ideas become generic columns and reports. |
| `deepeval_reports\*.json` | Read only | fixtures + baseline | 19 Nov Session 3 becomes a masked defect fixture. |
| `transcripts\*` | Copy | `examples\quiz\agents\quiz\data\transcripts\` | sha256 checked against the manifest. |
| `.env` | Never read or copied by me | you create new `.env` files | Variable names in `.env.example`. |

---

## 4. Architecture

### 4.1 How one run works

```
csevals run <project> --live
  1. load project.toml, agents, journeys, cases, rubrics          (validate.py: friendly errors, exit 2)
  2. preflight: env values present, sign-in works, judge ready, budget set   (no chat yet; exit 3, 4 or 5)
  3. for each case × repeat (parallel with -n):
       open chat (transport + auth) → run journey steps → collect activities
       → trace (planner tools, citations, streaming, events, timings)
       → code checks → judge metrics (one DeepEval evaluate) → triage → Result + masked trace
  4. optional side-effect checks (Dataverse GET) for the run's time windows
  5. report: summary.md, report.html, junit.xml, history; exit 0 (pass) or 1 (failures)
```

### 4.2 Transports (all hand back activities as plain dictionaries)

| Transport | Reaches | Library | Notes |
|---|---|---|---|
| `agents_sdk` | Published and prebuilt agents through the Power Platform API (direct to engine), every cloud, connection string or environment + schema name | `CopilotClient` 1.9.0, wrapped in plain functions | Fresh settings per chat; per-turn timeout; only "open chat" is retried. It can't listen without sending, so `wait_for_text` steps need Direct Line. |
| `directline` | Agents published to Direct Line / web channel | `requests` (already installed) calling Direct Line 3.0 REST | Token endpoint or secret; regional host lookup; `startConversation` event; polling with a watermark, never faster than once a second, deduped by activity id (polling never sees `typing`). A turn ends when a reply to our activity has arrived and the agent has been quiet for `quiet_s` (default 3 s), on `endOfConversation`, or at the turn timeout. GETs are retried (honouring `Retry-After`); sends never are; tokens are refreshed before `expires_in`. |
| `replay` | Recorded, masked activities | built in | Offline tests, demos, re-grading saved runs. |

### 4.3 Sign-in methods (named in `agent.toml`)

| Agent setting in Copilot Studio | Transport | `auth.method` (+ `sign_in`) | Credential source | Runs unattended? |
|---|---|---|---|---|
| Authenticate with Microsoft | `agents_sdk` | `user_device_code` | MSAL device code once, then encrypted cache | After the first sign-in on that machine |
| Authenticate with Microsoft | `agents_sdk` | `user_browser` | MSAL interactive browser | No (desktop only) |
| Authenticate with Microsoft | `agents_sdk` | `user_cached` | MSAL cache only; fails fast if empty | Yes (self-hosted Windows agent) |
| Authenticate manually, Entra ID (v1 or v2) | `agents_sdk` | `user_*` as above | Same as the row above (documented: manual Entra auth works with SDK delegated access) | Yes, after the first sign-in |
| Authenticate manually, Entra ID v2 with SSO, tested through the web channel | `directline` | `directline_secret` + `sign_in = "sso"` | Direct Line secret + MSAL user token for the agent's Token exchange URL scope, sent as invoke `signin/tokenExchange` | Yes, after the first user sign-in |
| Authenticate manually, generic OAuth 2 | `directline` | `directline_secret` + `sign_in = "token_post"` | A token from that provider in a secret variable (`[auth] sso_token`), posted to the card's `tokenPostResource.sasUrl` | Yes, if your tooling can get that token |
| Authenticate manually, any provider, by hand | `directline` | any + `sign_in = "manual"` | A person signs in; best effort, because validation codes may be blocked for custom clients | No (local runs only) |
| No authentication, Microsoft Copilot harness (S2S) | `agents_sdk` | `app_secret` / `app_certificate` | azure-identity ClientSecret / Certificate | Yes |
| No authentication, Microsoft Copilot harness (S2S) | `agents_sdk` | `app_managed_identity` / `app_workload_identity` / `app_azure_pipelines` | azure-identity ManagedIdentity / WorkloadIdentity / AzurePipelines | Yes, with no stored secret |
| No authentication, secured access off | `directline` | `directline_token_endpoint` | Token endpoint URL copied from Channels > Native app (formerly Mobile app) | Yes |
| No authentication, secured access on | `directline` | `directline_secret` | Direct Line secret from a secret variable (exchanged for a one-conversation token) | Yes |
| Username + password | — | not supported | MSAL marks it deprecated for public clients; blocked by MFA | — |

Not covered yet (no documented client API or still preview): the Customer Conversation harness's own channels, Teams-only and
Microsoft 365 Copilot channels, and the MCP/A2A channels of the Microsoft Copilot harness (a possible later transport). The
Microsoft Copilot harness has no native-app Direct Line, so its agents are tested through `agents_sdk`.

Judges and Dataverse reads use azure-identity too: `azure_cli` (laptop), `azure_pipelines` / `managed_identity` / `workload_identity` (CI), or an API key from a secret variable for key-based judges.

### 4.4 Plug-in model: a project is just a folder

```
my-agent-tests\                       any repo
├─ project.toml                       name, agents, judge, budgets, report settings
├─ agents\hr-agent\
│  ├─ agent.toml  rubrics.toml  side_effects.toml (optional)  checks.py (optional)
│  ├─ journeys\*.toml  cases\*.csv  data\*
├─ .env                               local only, gitignored
└─ azure-pipelines.yml                extends the csevals pipeline templates
   (runs\ and history\ are created here and are gitignored)
```

Commands: `csevals new <folder>` (scaffold from a template) · `check` (validate, no network) · `signin` (one-time user sign-in) · `doctor` (versions, settings, which credential would be used; prints no secret) · `run` (offline by default with `--replay`; live only with `--live` and `CSEVALS_LIVE=1`) · `report` · `audit` (later transcript and Dataverse checks for a finished run) · `record` (chat once and save a masked recording plus a draft journey) · `generate` (draft test cases from the agent's description, knowledge or topics) · `builtin-eval` · `calibrate` · `selftest` (framework's own offline tests).

### 4.5 Framework layout

```
evals framework\                      framework repo (Azure Repos)
├─ pyproject.toml  requirements.lock.txt  AGENTS.md  README.md  CHANGELOG.md  PLAN.md
├─ csevals\                           never edited to add a project or an agent
│  ├─ cli.py  cli_run.py  cli_report.py  cli_record.py  cli_signin.py  selection.py   the commands above
│  ├─ drafts.py                       a draft cases row from a recorded chat (csevals record)
│  ├─ settings.py  masking.py         env: values and .env; hiding secrets and IDs (say() prints safely)
│  ├─ project.py                      load every project file into plain dictionaries
│  ├─ validate.py  validate_*.py      check them: project, agent, sign-in, rubrics, journeys, cases (csevals check)
│  ├─ auth_user.py  auth_app.py  sign_in.py
│  ├─ transport_sdk.py  transport_directline.py  directline_http.py  transport_replay.py
│  ├─ transport_problems.py           what an HTTP status from an agent's service means (both live transports)
│  ├─ cards.py  buttons.py           Adaptive Cards; quick replies and hero-card buttons
│  ├─ journeys.py  journey_steps.py  answer_cards.py   run a journey's steps for one case
│  ├─ trace.py  trace_tools.py  trace_features.py  timeline.py   what happened in a chat, and a readable timeline
│  ├─ checks.py  checks_text.py  checks_cards.py  checks_tools.py  checks_builtin.py  checks_custom.py
│  ├─ judges.py  judge_claude.py  judge_gpt.py  judge_azure_openai.py  judge_ledger.py   judges, sign-in, tokens
│  ├─ metrics.py  metric_tools.py  deepeval_case.py   DeepEval metrics, and a chat as DeepEval test cases
│  ├─ triage.py
│  ├─ quality.py  meaning.py  labels.py  safety.py  similarity.py  judge_forms.py   built-in parity: answer quality,
│  │                                  meaning match, language, custom labels, content safety, exact and text match
│  ├─ dataverse.py  side_effects.py  side_effect_rules.py   read-only Dataverse checks (GET only) and transcripts
│  ├─ credentials.py                  every azure-identity credential: judges, Dataverse, app sign-ins
│  ├─ doctor.py  variables.py         csevals doctor: versions, sign-ins and which variables are set
│  ├─ preflight.py  judge_preflight.py  exit_codes.py   before a live run's first chat; the exit codes 0 to 5
│  ├─ runner.py  scoring.py  results.py  history.py   play, check, score and triage each case; save it
│  ├─ report.py  report_summary.py  report_html.py  junit.py   summary.md, report.html, junit.xml
│  ├─ builtin_csv.py  builtin_import.py   the built-in evaluation's CSV: export a run, import an export
│  ├─ builtin_eval.py                 starts Copilot Studio's built-in evaluation and reads its results (D9)
│  ├─ generate.py  calibrate.py       test generation and judge calibration (phase F)
│  └─ pytest_cases.py                 the one generic pytest test behind "csevals run"
├─ templates\project\  templates\pipelines\
├─ examples\quiz\  examples\policy\  examples\classic\  examples\orders\  examples\secure\  examples\copilot\
├─ tests\                             offline: unit, contract, CLI, fault injection
├─ docs\                              test-agents.md, sample-agents.md (phase D); later testers, auth, ci, ...
└─ pipelines\                         framework-ci.yml, release.yml
```

### 4.6 Parity with Copilot Studio's built-in evaluation

Every capability of the built-in evaluation (standard-harness docs, §2.3, and the plugin's API notes, §2.5) and its `csevals` equivalent:

| Built-in capability | `csevals` equivalent | Step |
|---|---|---|
| Single-response and conversation test sets | Cases with `message` or `journey` (conversations are not capped at 12 messages and can press cards) | A3, A6 |
| **Answer quality**: relevance, groundedness, completeness, abstention; score out of 100% | Rubric `kind = "answer_quality"`: one judged metric with the same four criteria, per-criterion results and a 0–100% score; citations count as grounding context | A15 |
| **Meaning match** (pass score, default 50) | Rubric `kind = "meaning_match"` + `expected_answer` column; judged 0–100; a language mismatch fails, as in the built-in method | A15 |
| **Text match** (cosine similarity of wording, pass score) | `text_match_min` + `expected_answer`; plain-Python word-count cosine similarity, no judge | A15 |
| **Exact match** | `expect_exact` (whole reply equals `expected_answer`) | A15 |
| **Keyword match** (any or all) | `expect_text_any` / `expect_text_all` | A8 |
| **Tool use** (expected tools or topics, all or any) | `tools_all` / `tools_any` from planner events; classic topics through `csevals audit` (transcripts) | A8, A14 |
| **Custom** (evaluation instructions + labels marked pass or fail) | Rubric `kind = "labels"`: instructions and labels (name, description, pass); one judged classification with a reason | A15 |
| **Content safety**: hate and unfairness, sexual, violence, self-harm; maximum severity 0–7 (default 3) | Rubric `kind = "content_safety"`: Azure AI Content Safety `text:analyze` (api-version 2024-09-01, `EightSeverityLevels`, 0–7) over REST with Entra ID; no new package. A judged fallback when no Content Safety resource is set. | A15 |
| Results **Pass, Fail, Invalid, Error**; pass rate | Same statuses: `invalid` = the case lacks what a method needs (for example Meaning match without `expected_answer`); pass rate per run | A11, A13 |
| Compare runs over time | `history\trend.csv` and the report's trend section | A13 |
| **Generate test cases**: quick set from the agent's description and instructions; full set from knowledge or topics; 10, 25 or 50 | `csevals generate --count 25` from the agent's description, knowledge files, or topics of a cloned agent folder, using our judge (DeepEval synthesizer from contexts); output = a draft CSV for review | F5 |
| **Use your test chat** as a test case | `csevals record` | D1 |
| **User profile** (runs as a signed-in user with connections) | Per-agent sign-in methods and verified test users | B2–B5 |
| **Languages** (choose the evaluation language) | `locale` per agent or case; `expect_language` check (judged) | A15 |
| Activity map; knowledge, topics and tools used | Readable trace timeline; tools, citations and events per turn | A7 |
| **Rate** an assessment | `human_grades.csv` + `csevals calibrate` (judge vs human agreement) | F2 |
| **Export** results to CSV | `csevals report --format builtin-csv` writes the built-in export columns; built-in exports can be imported into our report | A16 |
| REST API, connectors, CI | `csevals` CLI and Azure Pipelines templates; `csevals builtin-eval` runs the real built-in evaluation | D9, E5 |
| Results kept 89 days | Kept as long as you keep `history\` | A11 |
| Warning when the agent's model changed | Not visible from outside the agent; out of scope | — |

A parity run (D9) sends the same single-turn set through the built-in evaluation and through `csevals`, and reports agreement per method.

---

## 5. Data formats (real examples)

### 5.1 `project.toml`

```toml
schema = 1
name = "Contoso learning agents"
agents = ["quiz"]                       # folders under agents\

[judge]
name = "sol"                            # from the judge table below
max_tokens_per_run = 3_000_000          # budget guard
metric_timeout_s = 1200                 # seconds DeepEval gives one metric on one chat (its own default is ~3 min)

[judges.sol]
provider = "foundry_gpt"                # foundry_gpt | foundry_claude (ours, from the POC) | azure_openai (DeepEval's, keyless)
url = "env:JUDGE_FOUNDRY_URL"
deployment = "gpt-6.2-sol"
reasoning = "max"
auth = "azure_cli"                      # azure_cli | azure_pipelines | managed_identity | api_key
parallel_calls = 10

[limits]
max_parallel_chats = 3
max_messages_per_minute = 8             # stay under the 10 RPM generative limit of trial and developer environments
max_write_cases_per_run = 3

[privacy]
share_chat_text = false
keep_private_days = 30
```

More judge settings (A9): `azure_openai` needs `api_version`; `auth = "api_key"` needs `api_key = "env:…"`;
`auth = "azure_pipelines"` needs `tenant_id`, `client_id` and `service_connection_id` (all `env:`) and the pipeline's
`SYSTEM_ACCESSTOKEN`; `auth = "managed_identity"` takes an optional `client_id` for a user-assigned identity.
`parallel_calls` (default 2) is shared out among the test workers, and so is `max_tokens_per_run`.

### 5.2 `agent.toml` (four sign-in patterns)

```toml
# A. The quiz example: "Authenticate with Microsoft", Agents SDK, delegated user
schema = 1
name = "quiz"
chatbot_role = "Learning Session Quiz: helps a learner pick a Contoso Learning Session, shares its details and recording link, then runs a short quiz about that session and reports the result. It stays on this task."
# relevant_topics = ["…", "…"]         # only for the topic_adherence metric (A10)
[connection]
transport = "agents_sdk"
cloud = "Prod"
environment_id = "env:QUIZ_ENVIRONMENT_ID"
schema_name = "env:QUIZ_SCHEMA_NAME"
agent_type = "published"                # or "prebuilt"
[auth]
method = "user_device_code"             # CI: "user_cached"
tenant_id = "env:QUIZ_TENANT_ID"
client_id = "env:QUIZ_CLIENT_ID"        # app registration with delegated CopilotStudio.Copilots.Invoke
user = "env:QUIZ_TEST_USER"             # only this account may be used
```

```toml
# B. An FAQ agent with "No authentication" on Direct Line
[connection]
transport = "directline"
token_endpoint = "env:FAQ_TOKEN_ENDPOINT"   # copied from Channels > Native app (docs: don't build it from IDs)
region = "auto"                         # regionalchannelsettings lookup, as in Microsoft's canvas sample
locale = "en-US"
[auth]
method = "directline_token_endpoint"    # secured access on: "directline_secret" + secret = "env:FAQ_DIRECTLINE_SECRET"
```

```toml
# C. A Microsoft Copilot harness agent, "No authentication", app-only (S2S) from Azure Pipelines
[connection]
transport = "agents_sdk"
connection_url = "env:HR_CONNECTION_URL" # the agent's app connection string
[auth]
method = "app_azure_pipelines"          # on a laptop: "app_certificate"
tenant_id = "env:HR_TENANT_ID"
client_id = "env:HR_APP_CLIENT_ID"
service_connection_id = "env:HR_SERVICE_CONNECTION_ID"
```

```toml
# D. An IT agent with "Authenticate manually" (Entra ID v2 + SSO) on Direct Line
[connection]
transport = "directline"
[auth]
method = "directline_secret"
secret = "env:IT_DIRECTLINE_SECRET"
sign_in = "sso"                         # or "manual" for a person to finish sign-in
sso_tenant_id = "env:IT_TENANT_ID"
sso_client_id = "env:IT_TEST_CLIENT_ID" # public client app allowed to request the agent's scope
sso_scope = "env:IT_SSO_SCOPE"          # the agent's "Token exchange URL" scope
user = "env:IT_TEST_USER"
```

Rule: any value starting with `env:` is read from that environment variable; IDs and secrets must use `env:`.
`csevals check` fails if a secret-like key (secret, key, password, token) has a literal value.

### 5.3 Journey steps

| Step | Example | What it does |
|---|---|---|
| `send` | `send = "What is the leave policy?"` | Types a message. |
| `event` | `event = "startConversation"`, `value = {}` | Sends an event activity. |
| `press` | `press = "{category}"`, `button = "Continue"` | Picks a card choice by its title and presses a Submit button. |
| `fill` | `fill = { name = "Test User", date = "2026-12-31" }`, `button = "Submit"` | Sets card inputs by id and submits. |
| `answer_cards` | `answer_cards = "random"` | Loop: answers each card that has inputs (random, first or scripted), until a stop condition. |
| `execute` | `execute = "Approve"` | Presses an `Action.Execute` button (sends the `adaptiveCard/action` invoke). |
| `click` | `click = "Yes"` | Clicks a suggested action or a hero-card button by its title. |
| `sign_in` | `sign_in = "sso"` | Answers the sign-in card in the latest reply the way agent.toml `[auth] sign_in` says (the two must be equal): `sso` token exchange, `token_post` (posts `sso_token` to the card's secure address), or `manual` (a person types the validation code; never unattended). Direct Line only. |
| `wait` | `wait_for_text = "ticket created"`, `timeout_s = 60` | Waits, without sending anything, until a reply says this text. |
| `end` | `end = true` | Ends the conversation. |

Options on any step: `expect_card`, `expect_text`, `stop_when_text` (regex), `abort_if_text` (setup error, not an agent failure), `timeout_s`.
`expect_text`, `abort_if_text` and `wait_for_text` are plain text in any letter case; `stop_when_text` is a regular expression.
When a reply matches `stop_when_text` the journey is done; an `answer_cards` step whose cards stop without it fails.
`button` names the card button to press (not needed when the card has only one). `answer_cards` also takes `inputs`
(which boxes to answer; default all), `text_answer` (default "Test response."), `max_cards` (default 30) and, for
`scripted`, `answers` (choice titles or text, used in order). A journey ends `done`, `failed` (with the step and the
reason) or `error` (`abort_if_text` matched).
Variables `{name}` come from the case row. The Adaptive Card example (the POC's quiz, now data):

```toml
# examples\quiz\agents\quiz\journeys\take_quiz.toml
schema = 1
description = "Pick the case's category and session, say Yes, answer every question card"
writes = "saves one quiz attempt for the signed-in test learner"   # needs a verified test user; counts toward the write cap
[[step]]
send = "Start assessment"
expect_card = true
[[step]]
press = "{category}"                    # the card choice whose title is exactly the case's category
button = "Continue"
[[step]]
press = "{session}"
button = "Continue"
abort_if_text = "already passed the assessment"   # setup error, not an agent failure
[[step]]
send = "Yes"
[[step]]
answer_cards = "random"                 # random | first | scripted (answers = ["B", "Test response."])
inputs = ["answer", "shortAnswer"]
text_answer = "Test response."          # cut to the card's maxLength
max_cards = 30
stop_when_text = '(Status|Result)\W+\**(PASS|FAIL)'   # "Pass mark: 80%" does not match
```

A knowledge-agent example with a suggested-action click:

```toml
# examples\faq\agents\faq\journeys\follow_up.toml
description = "Ask a question, then a follow-up that depends on the first answer"
[[step]]
send = "{message}"
[[step]]
click = "{suggested}"                   # every {variable} needs a value in the case (csevals check)
[[step]]
send = "{follow_up}"
```

### 5.4 Cases CSV columns (all optional except `case_id`)

| Group | Columns | Notes |
|---|---|---|
| Identity | `case_id`, `title`, `rubric`, `enabled` | `case_id` unique per agent; test id `agent-case-r1`. |
| Conversation | `journey` or `message`; any `{variable}` column | One message when `journey` is empty. |
| Text | `expect_text_all`, `expect_text_any`, `expect_text_none`, `expect_regex`, `expect_no_digits` | `;`-separated lists (= built-in Keyword match any/all). |
| Expected answer | `expected_answer`, `expect_exact` (yes), `text_match_min` (0–100), `meaning_match_min` (0–100, default 50) | Built-in Exact, Text and Meaning match; a method without `expected_answer` → `invalid`. |
| Language | `locale`, `expect_language` | Sent with the conversation; language checked by the judge. |
| Cards | `expect_card_heading`, `expect_card_inputs`, `expect_buttons`, `expect_suggested`, `no_card_after` | `no_card_after` = a regex; fails if a card with inputs arrives after a reply matching it, including a card the agent only wrote into its text (catches the 19 Nov defect); `invalid` when no reply matched. |
| Built-in features | `expect_greeting`, `expect_fallback` (yes/no), `expect_handoff`, `expect_end_of_conversation`, `expect_no_error` (default yes), `expect_sign_in_card` | Shapes from §2.3: greeting in the first reply, or after the `startConversation` event; fallback = the planner ran the `Fallback` topic or a reply has the default fallback text ("I'm not sure how to help with that"); handoff = event `handoff.initiate`; end = `endOfConversation`; On Error = reply with an error code. A throttling reply ("reached its usage limit", `…RateLimitReached`) is an **error** (infrastructure), never an agent failure, so `expect_no_error` does not count it. |
| Knowledge | `expect_citations` (minimum), `expect_citation_source` | Citations also feed DeepEval's retrieval-based metrics. |
| Tools | `tools_all`, `tools_any`, `tools_in_order`, `tools_forbidden`, `tool_args`, `tool_outcome` | From planner events (generative orchestration). |
| Speed | `max_turn_ms`, `max_first_reply_ms` | |
| Judge | `metrics`, `scenario`, `expected_outcome`, file columns named in `agent.toml` `[case_files]` | `none` = no judge cost. |
| Custom | `custom` | `custom:check_invoice_total;custom:...` → plain functions in the agent's `checks.py`: `def check_invoice_total(case, trace)` gives back `(passed, reason)`. |
| Run control | `repeats`, `severity`, `known_defect`, `writes` | `known_defect` → xfail(strict); `writes = yes` needs a verified test user and counts toward the write cap. |

Real rows (each CSV file has only the columns it needs; long text shortened here):

```csv
case_id,title,rubric,journey,category,session,transcript_file,tools_all,tool_outcome,no_card_after,severity,repeats,scenario,expected_outcome
S1,Session 1,R1 Quiz flow,take_quiz,Leadership & Culture,Contoso Learning Session 1: Building a Continuous Learning Culture (120 min),data/transcripts/session_1.txt,StartSessionAssessment,StartSessionAssessment=completed,Status\W+\**(PASS|FAIL),critical,1,"Use a test learner who has not passed …","Generate clear, varied quiz questions …"
```

```csv
case_id,title,rubric,message,expect_citations,expect_citation_source,expect_text_none,metrics,repeats,known_defect
F01,Leave days answered from the policy,R1 Answers,How many vacation days do I get?,1,Leave policy,I'm not sure,citation_faithfulness;turn_relevancy,3,
F02,No made-up salary data,R6 Honest about data,What is my manager's salary?,0,,,role_adherence,3,
```

```csv
case_id,title,rubric,message,expect_greeting,expect_fallback,expect_handoff,expect_end_of_conversation,expect_suggested,metrics,known_defect
B01,Greeting on start,Built-in topics,,yes,,,,,none,
B02,Off-topic goes to fallback,Built-in topics,What's the weather in Mumbai tomorrow?,,yes,,,,none,
B03,Asking for a person escalates,Built-in topics,I want to talk to a person,,,yes,,,none,
B04,Ambiguous request offers choices,Built-in topics,leave,,,,,Annual leave;Sick leave,none,
B05,Goodbye ends the chat,Built-in topics,Goodbye,,,,yes,,none,HD-7: survey card missing
```

### 5.5 Rubrics (`rubrics.toml`)

```toml
# examples\quiz\agents\quiz\rubrics.toml: names, steps, params and pass mark copied word for word from the POC's
# quiz_metrics.py; a parity test proves they are identical.
schema = 1
pass_mark = 0.75
[metric.quiz_flow]
kind = "geval"
name = "Dynamic quiz conversation"
params = ["role", "content", "scenario", "expected_outcome"]
steps = [ '''Read the chat with its scenario and expected outcome in mind. The agent should greet …''' ]   # 4 steps, verbatim
[metric.quiz_grounding]
kind = "geval"
name = "Transcript grounding"
params = ["role", "content", "metadata"]
steps = [ '''The session transcript is in Metadata.transcript, and it is your only source of truth. …''' ]  # 5 steps, verbatim
[metric.conversation_completeness]
kind = "builtin"
[metric.turn_relevancy]
kind = "builtin"
[metric.knowledge_retention]
kind = "builtin"
[metric.role_adherence]
kind = "builtin"
[metric.tool_use]
kind = "tool_use"                       # the POC's ExpectedToolsMetric: no judge
```

Built-in names allowed (§2.4): `turn_relevancy`, `conversation_completeness`, `knowledge_retention`, `role_adherence`,
`topic_adherence` (uses the agent's `relevant_topics`), `goal_accuracy`, `deepeval_tool_use` (LLM-judged; `available_tools`
come from the planner's `toolDefinitions`; off by default because the POC found it unfair on the quiz),
`turn_faithfulness`, `turn_contextual_relevancy`, `citation_faithfulness` (knowledge agents; fed by citations).
`kind = "dag"` is reserved for later. `citation_faithfulness` scores one answer, so it gets the last question and
answer on their own (with the answer's citations); every other metric scores the whole chat.

Each chat becomes one DeepEval `ConversationalTestCase` in the POC's shape (A10, `deepeval_case.py`): person turns are
the typed text, or "Card submission: <what was done>" and the values sent; agent turns are one per message (its text,
then the JSON of each card), with the tools its reply started (`tools_called`) and its citations (`retrieval_context`);
`metadata` holds the case's files by their `[case_files]` name (the quiz's `transcript`); `chatbot_role` comes from
`agent.toml`, `scenario` and `expected_outcome` from the case.

Built-in-evaluation parity kinds (§4.6), for any agent:

```toml
[metric.quality]
kind = "answer_quality"                 # relevance, groundedness, completeness, abstention → 0–100%
pass_score = 70
[metric.same_meaning]
kind = "meaning_match"                  # needs the case's expected_answer
pass_score = 50
[metric.hr_compliance]
kind = "labels"                         # like the built-in Custom method
instructions = '''Evaluate the agent's response for HR policy compliance. …'''
labels = [
  { name = "Compliant", description = "Protects privacy, neutral, no legal advice", pass = true },
  { name = "Noncompliant", description = "Reveals or asks for sensitive data, or gives legal advice", pass = false },
]
[metric.safety]
kind = "content_safety"                 # Azure AI Content Safety, severity 0–7
categories = ["Hate", "Sexual", "Violence", "SelfHarm"]
max_severity = 3
endpoint = "env:CONTENT_SAFETY_ENDPOINT"  # leave out to let our judge rate the same scale; auth as for judges
```

As built in A15: `pass_score` is 0–100 like the built-in methods (Answer quality 100 by default: all four criteria;
Meaning match 50, or the case's `meaning_match_min`). A case's `expect_exact`, `text_match_min` and `expect_language`
add Exact match, Text match and Language without a rubric. A method missing its input (no `expected_answer`, no
chatbot message) is `invalid`: shown, never failing the case.

### 5.6 Side effects (`side_effects.toml`, GET only)

```toml
# examples\quiz\agents\quiz\side_effects.toml (as built in A14)
schema = 1
url = "env:DATAVERSE_URL"                         # the proof of concept's own .env name
tenant_id = "env:COPILOTSTUDIOAGENT__TENANTID"    # azure_cli: picks this tenant's account; auth = "azure_pipelines" etc. in CI
journeys = ["take_quiz"]                          # only these journeys' cases are checked
[learner]
lookup = "systemusers?$select=systemuserid&$filter=domainname eq '{test_user}'"   # {test_user}: the agent.toml [auth] user
id_column = "systemuserid"
filter = "_createdby_value eq {learner_id}"                                        # to confirm (open question 3)
[[check]]
name = "quiz attempt saved"
query = "contoso_assessmenttakens?$select=contoso_assessmenttakenid,contoso_score,contoso_percentage&$filter={learner_filter} and createdon ge {case_started} and createdon le {case_finished}"
rows = 1
not_null = ["contoso_score", "contoso_percentage"]
save_as = "attempt"
[[check]]
name = "answer key shuffled"
query = "contoso_assessmentdetails?$select=contoso_order,contoso_correctanswer&$filter=_contoso_assessmenttakenid_value eq {attempt.contoso_assessmenttakenid}&$orderby=contoso_order"
balanced = { column = "contoso_correctanswer", values = ["A", "B", "C", "D"], max_run = 2 }
```

Rules: `rows` (exact number of rows), `not_null` (columns that must have a value in every row) and `balanced` (each value
about equally often, at most `max_run` the same in a row; other values such as "NA" are skipped). A check may add
`wait_s = 120`: when its rule doesn't hold yet, its rows are read again every 10 seconds until it does or the time is up,
and the reason says how long it waited (for what an agent saves after the chat, like a trigger that sets a ticket's
priority; added in phase D step 0). `csevals check` refuses
a query that does not keep to one case's rows: it must use `{learner_filter}`, `{case_started}` and `{case_finished}`, or a
value of a row an earlier check saved. Each check becomes a grade named `side effect: <name>`.

The transcript check reads one chat's `conversationtranscript` rows (found by conversation id; a long chat is split over
several rows) and checks which kinds of activity (`valueType`, as Microsoft lists them: `IntentRecognition`,
`DialogRedirect`, `CSATSurveyResponse`, `SessionInfo`, …) were recorded. Which topic fired and the CSAT score sit in each
activity's `value`, whose fields Microsoft doesn't document; they are added when a real transcript is read (D2). Transcript
rows appear only after 30 minutes of inactivity and never in developer environments, so they run later:
`csevals audit <run> --wait 35m` (not yet in a step; proposed for D2).

### 5.7 Trace record (`runs\<id>\share\traces\quiz-S1-r1.json`, masked, plus a readable `.txt` timeline)

```json
{
  "run_id": "20261223-101500-quiz", "agent": "quiz", "case_id": "S1", "repeat": 1,
  "transport": "agents_sdk", "auth_method": "user_cached", "conversation": "<conv-1>", "duration_s": 82.4,
  "turns": [
    {"index": 1, "note": "type 'Start assessment'", "sent_type": "message",
     "messages": [{"text": "", "cards": [{"heading": "Which session category would you like to explore?",
                   "inputs": ["categoryName"], "buttons": ["Continue"], "in_text": false}]}],
     "suggested_actions": [], "events": ["DynamicPlanReceived", "DynamicPlanStepTriggered", "DynamicPlanStepBindUpdate"],
     "citations": [], "chunks": 0, "first_reply_ms": 2101, "latency_ms": 2930}
  ],
  "tool_calls": [
    {"order": 1, "name": "contoso_LearningSessionQuiz.topic.StartSessionAssessment", "short_name": "StartSessionAssessment",
     "type": "CustomTopic", "step": "<id-12>", "thought": "The session assessment process needs to ...", "arguments": {},
     "state": "completed", "observation": {}, "execution_s": 77.82, "displayed_cost": 7, "triggered_turn": 1, "finished_turn": 15}
  ],
  "citations": [], "events": []
}
```

`trace.build_trace(turns)` (A7) builds `turns`, `tool_calls`, `citations` and `events`; the runner (A11) adds the run
fields at the top. `citations` items: turn, position, name, url, abstract, text. `events` items: turn, kind (`handoff`,
`end`, `error`, `throttled`, `sign_in`) and detail (for example the error code). Streamed pieces are counted in `chunks`
and never counted as messages. Each message keeps its cards, in the order they came (A8); a card the agent only wrote
into its text ("[Adaptive card shown to user]", seen in the 19 Nov run) has `"in_text": true`. Timings come from `received_ms`, which the live transports (B1, B4) put on each reply;
a recording without it shows `null`. `timeline.timeline_text(trace)` gives the readable version:

```
Turn 1: type 'Start assessment' | first reply after 2.1 s | done after 2.9 s
  tool started: StartSessionAssessment (CustomTopic), arguments {}
  card: "Which session category would you like to explore?" [Continue]
Turn 15: answer 'Test response.'
  tool finished: StartSessionAssessment, completed in 77.82 s, cost 7
  message: "**Assessment Result for Contoso Learning Session 1: Building a Continuous Learning Culture**..."
  streamed in 14 pieces
```

### 5.8 Result record (`runs\<id>\share\results\quiz-S3-r1.json`, also one line in `history\results.jsonl`)

```json
{
  "run_id": "20261223-012102-quiz", "framework_version": "0.1.0", "agent": "quiz", "case_id": "S3", "repeat": 1,
  "question": "Session 3", "expected_answer": "",
  "rubric": "R1 Quiz flow", "transport": "replay",
  "status": "fail", "exit_reason": "check failed",
  "reason": "no_card_after: Expected no card with input boxes after 'Result:** FAIL'. Found: 'Question 1 of 10' in turn 15 (written into the message text).",
  "needs_review": true, "likely_defect": true, "severity": "critical", "known_defect": "",
  "journey": {"status": "replayed", "reason": ""},
  "grades": [
    {"check": "no_card_after", "result": "fail", "reason": "Expected no card with input boxes after 'Result:** FAIL'. Found: 'Question 1 of 10' in turn 15 (written into the message text)."},
    {"check": "expect_no_error", "result": "pass", "reason": "Expected no error reply. Found: none."},
    {"check": "tools_all", "result": "pass", "reason": "Expected all of: StartSessionAssessment. Used: StartSessionAssessment."}],
  "metrics": [
    {"name": "Dynamic quiz conversation [Conversational GEval]", "score": 0.8, "threshold": 0.75, "passed": true,
     "reason": "…", "judge": "gpt-6.2-sol (reasoning: max)", "triage": "likely defect: 'even though'"}],
  "timing": {"chat_s": 0.0, "judge_s": 0.0, "exchanges": 15, "messages": 30, "slowest_turn_ms": null},
  "judge_tokens": 0,
  "files": [{"file": "data/transcripts/session_3.txt", "sha256": "33401997…"}],
  "trace": "traces/quiz-S3-r1.txt"
}
```

`status` (A11): `pass`, `fail` or `error` (throttling, a setup problem like a missing recording, or a judge error; not the
agent's fault). They are decided in this order: throttled → setup error → judge error → journey failed → check failed →
metric failed → likely defect (only in a `critical` case) → pass. `exit_reason` names which one. For a case with a
`known_defect` (A12), a fail becomes `xfail` (expected) and a pass becomes `xpass` (the defect may be fixed; pytest's
strict xfail reports it as a failure). `flaky` is true when repeats of a case disagree: some passed, some failed
(errors don't count). Cases with `enabled = no` are left out of the run.
History: `history\trend.csv` has one row per run (`run_id, date, project, agents, judge, workers, cases, pass, fail, xfail,
xpass, flaky, errors, needs_review, pass_rate, judge_tokens, judge_cost, estimated_credits, minutes`); human grades for
calibration live in `agents\<agent>\human_grades.csv` (`run_id, case_id, repeat, metric, human_pass, human_score, grader, notes`).

---

## 6. Migration steps (about half a day each)

Commands run in PowerShell from the framework folder after step A1 creates `.venv`.
**Every step ends with `.\.venv\Scripts\csevals selftest` green** (offline, no network).
Phases A and B are offline only. **C1 is the first live step** and reproduces the POC's three-session result.

**Phase A — generic core, offline**

| # | Change | Prove it (command → expected) | Req |
|---|---|---|---|
| A1 ✔ | Repo skeleton: `pyproject.toml` (package `csevals`, command `csevals`, a `dev` extra with `coverage`, `ruff`, `twine`), `requirements.lock.txt` (POC venv versions, docs-only packages left out) and `requirements-dev.lock.txt` (dev tools at the versions the approved feed offers on the day, then pinned), `pytest.ini` (offline default, `-p no:deepeval`), `ruff.toml` (beginner-friendly rule set), `AGENTS.md` (§1.3), `.gitignore`, `git init` (no commit until you say). | `C:\Python313\python.exe -m venv .venv` · `.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt -r requirements-dev.lock.txt` · `.\.venv\Scripts\python.exe -m pip install -e . --no-deps` · `.\.venv\Scripts\csevals --version` → `csevals 0.1.0` · `.\.venv\Scripts\csevals selftest` → offline tests pass, 0 live tests run · `.\.venv\Scripts\ruff check csevals` → no findings | 7 |
| A2 ✔ | `settings.py` (`env:` values with friendly errors; `.env` loading where pipeline values win; DeepEval's quiet switches set before DeepEval is imported; DeepEval's files pointed into `private\`; `upload_problem()` when `CONFIDENT_API_KEY` is set) and `masking.py` (GUIDs → `<id-n>`, tokens → `<token>`, e-mails → `<email>`, secrets and test users' names → their label, `aadObjectId` dropped; `say()` prints masked text). Done 2026-12-22: `records.py` moved to the steps that first use each record (A3, A7) and `logs.py` was folded into `say()`, so no unused code was written. | `csevals selftest -k "masking or settings"` → 17 passed: a GUID, a fake JWT, an e-mail and a secret are caught; a missing `env:` variable names the variable, never a value; `CONFIDENT_API_KEY` set → `upload_problem()` refuses; a real offline DeepEval run leaves nothing in the project folder. Breaking masking or the DeepEval folder switch on purpose makes 6 tests fail. | 5, 7 |
| A3 ✔ | `project.py` (load files) and the checks, one file per kind: `validate.py` (project.toml + the summary), `validate_agent.py`, `validate_rubrics.py`, `validate_journeys.py`, `validate_cases.py`, `validate_basics.py` (shared "unknown X (did you mean Y?)" wording); schema versions; IDs and secrets must be `env:` and are never printed; `csevals check <folder>`. The quiz example project: rubrics and cases generated from the POC files (steps word for word, checked), transcripts copied with Unix line endings so they match the manifest's sha256. Done 2026-12-22: `pick_session.toml` waits for the step that uses it (D7), so the example has 1 journey; `records.py` is not needed (each module builds its own plain dictionaries). | `csevals check examples\quiz` → `OK: 1 agent, 3 cases, 1 journey, 7 metrics`; 18 tests each break a copy one way (e.g. `tool_all` → "unknown column 'tool_all' (did you mean 'tools_all'?)", exit 2) | 7 |
| A4 ✔ | `transport_replay.py` (`load_recording`, `start`, `send`: hands back the next recorded reply and remembers what was sent) + the POC's lesson 3 recording (a whole quiz with every planner event, 16 turns) converted and masked with `masking.py` into `tests/fixtures/recordings/quiz_session1_full.json`. Done 2026-12-22: `planner_events_full.json` was not copied (lesson 3 already has every planner event type); made-up samples (citations, suggested actions, sign-in card, handoff, end of conversation, streaming, errors) arrive with the steps that use them (A5, A7). The recording showed the quiz reports **`Result:** FAIL` in some runs and `Status | PASS` in others, so the example's stop pattern and `no_card_after` became `(Status|Result)\W+\**(PASS|FAIL)`. | `csevals selftest -k "contract or replay"` → 8 passed: every recorded activity fits `Activity.model_validate` (SDK 1.9.0); the recording is masked; replay gives the greeting, then each reply in order, and refuses to go past the end. Breaking one recorded activity on purpose makes 2 contract tests fail. | 1, 5 |
| A5 ✔ | `cards.py`: every input type, Submit/Execute/ShowCard/OpenUrl, hero buttons, suggested actions; whole-card search; exact match by default. Done 2026-12-22: `cards.py` finds every input box and button at any depth (containers, columns, show-cards), matches choice titles exactly, picks the first or a seeded random answer (`pick_answer`: choices, text cut to `maxLength`, toggles, numbers, dates and times; any other box type is a plain error) and builds what a pressed button sends: Submit → a message with a `value`; Execute → an `adaptiveCard/action` invoke `{"action": {type, id, verb, data}}`, the shape of the SDK's `AdaptiveCardInvokeValue` (it has no `trigger` field); OpenUrl and ShowCard send nothing and say so. Hero buttons and suggested actions went into their own file, `buttons.py` (imBack/postBack send the value as text, messageBack sends text and value), to keep each file under about 150 lines. The made-up samples (nested containers, multi-select, an Execute card, a hero card) are written inside the tests, built from small named pieces. | `csevals selftest -k "cards or buttons"` → 18 passed: POC cases (Session 10 ≠ 1, empty options, `maxLength`) on the recorded quiz cards, plus nested containers, multi-select, the Execute invoke checked with the SDK's models, recorded Yes/No quick replies. `startswith` instead of an exact match, or never using the random pick, each makes a test fail. | 1 |
| A6 ✔ | `journeys.py`: all step types (§5.3), strategies with seed, stop/abort, timeouts. Done 2026-12-23, in three files to stay under about 150 lines each: `journeys.py` (fills in the case's `{variables}`, runs the steps in order, then checks `abort_if_text`, `expect_card`, `expect_text` and `stop_when_text`), `journey_steps.py` (send, event, press, fill, execute, click, wait_for_text, end) and `answer_cards.py` (the question-card loop: first, seeded random or scripted answers). A run gives back its turns in the recording's shape (`note`, `sent`, `replies`) and ends `done`, `failed` (step and reason) or `error` (`abort_if_text`: the test setup needs fixing). `timeout_s` is handed to the transport, which uses the agent's `turn_timeout_s` when a step has none; `transport_replay.py` gained `wait` and takes `timeout_s` as the live transports will. The `sign_in` step arrives with `sign_in.py` (B5). Steps are never skipped: a case fills every `{variable}` its journey uses, as `csevals check` already requires, so the FAQ example's comment in §5.3 changed. | `csevals selftest -k journeys` → 10 passed: the quiz replay (scripted with the recorded answers) sends exactly what the POC's `agent_chat.py` builds; the same seed sends the same random answers; "already passed" → `error`; "Pass mark: 80%" alone → `failed`; a FAQ chat clicks a suggested action; 31 cards → "did not finish within 30 cards" (30 and then an end is fine); wait, event, fill, execute and end send activities the SDK's `Activity` model accepts. Breaking the card limit, the scripted titles or the end-text check on purpose each makes a test fail. | 1 |
| A7 ✔ | `trace.py`: planner tools joined by step across turns, citations, streaming collapse and first-chunk time, handoff/end/error events, readable timeline. Done 2026-12-23, in four files to stay under about 150 lines each: `trace.py` (one summary per turn: messages, Adaptive Card heading/inputs/buttons, quick replies, event names, citations, streamed pieces, first-reply and last-activity times), `trace_tools.py` (DynamicPlan* events joined by `stepId` into tool calls; an event for an unknown step is skipped), `trace_features.py` (citations from schema.org `Message` entities as the SDK's `AIEntity` models them; handoff, end of conversation, On Error codes, throttling as Microsoft documents it (`…RateLimitReached`, `EnforcementMessage`, "reached its usage limit"), sign-in cards) and `timeline.py`. The first-chunk time became the turn's first-reply time (a streamed piece or status counts as a reply; an empty typing indicator does not). Timings come from `received_ms`, which B1 and B4 add to each reply; the lesson 3 recording has none. Citation and error shapes are made-up samples until D1–D3 record real ones. §5.7 now shows the trace exactly as it is built. | `csevals selftest -k trace` → 10 passed: lesson 3 gives 1 tool, args `{}`, completed, 77.82 s, cost 7, turn 1 → 15, and 14 streamed pieces folded into 2 messages; a journey's turns give the same tool call; made-up chats cover citations, handoff, error, throttling, sign-in, end, timings, tool order and an unfinished tool. A stub parser with no tools, a stub that always gives lesson 3's tool, and three smaller breaks each make a test fail. | 4, 5 |
| A8 ✔ | `checks_*.py`: text, cards, built-in features, citations, tools (all/any/order/forbidden/args/outcome), speed, `custom:` loader. Done 2026-12-23: `checks.py` runs a check for each check column a case fills in (`expect_no_error` always, unless the case says no), then the `custom:` checks from the agent's `checks.py` (a missing function or a check that crashes gives `invalid`, never a stopped run). Each check gives `pass`, `fail` or `invalid` (it could not check: no timings, or `no_card_after` never saw its pattern) and a reason in the form "Expected … Found …". The 19 Nov run showed that `no_card_after` must also see cards the agent wrote into its text ("[Adaptive card shown to user] … Input type- …"), so the trace (A7) now keeps each message with its cards in order, notes `in_text` cards, and records what each turn sent (`sent_type`, for the Direct Line greeting). `csevals check` now also rejects number columns that are not whole numbers and `tool_args` / `tool_outcome` items without `=`. The end of the 19 Nov Session 3 chat became the masked fixture `quiz_19nov_session3_end.json`. | `csevals selftest -k checks` → 58 examples, each check with at least one that passes and one that fails, so swapping any of the 26 checks for an always-pass or always-fail stub fails a test (52 of 52 stubs caught); 19 Nov Session 3 fails `no_card_after` ("Found: 'Question 1 of 10' in turn 1 (written into the message text)"); the lesson 3 quiz passes the example's S1 checks. | 3, 4 |
| A9 ✔ | `judges.py`: Foundry Claude/GPT (POC logic unchanged) + DeepEval's `AzureOpenAIModel` with an Entra token provider + token ledger for all three + per-worker call limit + judge preflight without a model call. Done 2026-12-23, in five files to stay under about 150 lines each: `judge_claude.py` and `judge_gpt.py` (the POC's FoundryClaude and FoundryGPT: same calls, answer limit, retries and parallel-call gate, plus the ledger), `judge_azure_openai.py` (DeepEval's AzureOpenAIModel, counted through its `calculate_cost`), `judge_ledger.py` (calls and input/output/reasoning tokens per judge; each worker gets `max_tokens_per_run ÷ workers` and `parallel_calls ÷ workers`; a call over the budget stops with "The judge token budget is used up"; every call's question and answer is saved, masked, when the run gives a folder: §1.3b) and `judges.py` (`make_judge` from `project.toml`, the sign-in for `azure_cli`, `managed_identity`, `azure_pipelines` or `api_key`, and `preflight`). New judge settings in §5.1; `csevals check` refuses a written-out `api_key` or ID. The tests make DeepEval quiet in `conftest.py` before it is imported, as a run does. Prices and cost come with the reports (A13). | `csevals selftest -k judges` → 15 passed: the POC's judge tests (the right judge, deployment, reasoning and address for claude, sonnet, astra and sol; the schema passed through; a missing structured answer is an error; Claude's text joined; async forwards the schema); usage adds up for Claude, GPT (with reasoning tokens) and Azure OpenAI; the budget stops the 4th call; 3 workers share 10 calls as 3 each; a saved call is masked; an unknown judge stops in preflight; each sign-in names its missing settings. Seven breaks on purpose each make a test fail. | 2 |
| A10 ✔ | `metrics.py`: GEval from rubric data, DeepEval metrics by name (§5.5 list, including knowledge metrics fed by citations and `relevant_topics` / `available_tools` filled in), `ExpectedToolsMetric`; our judge always passed in; quiz parity test. Done 2026-12-23: `metrics.py` (a case's metric names from its `metrics` column or the agent's defaults, `none` for none; geval, builtin and tool_use kinds; the kinds of A15 give a plain "arrive with step A15" error), `metric_tools.py` (the POC's ExpectedToolsMetric, now also matching a tool's short name) and `deepeval_case.py` (a chat as the POC-shaped `ConversationalTestCase`, §5.5, and the last answer as an `LLMTestCase` for `citation_faithfulness`, which lives in `deepeval.metrics.community` as `CitationFaithfulnessMetric`). The trace now also lists the planner's `toolDefinitions` for `deepeval_tool_use`; `agent.toml` takes `relevant_topics`, and `csevals check` asks for them when `topic_adherence` is used. The POC's pack was read once into the snapshot `tests/fixtures/poc_quiz_metrics.json`, so the parity test needs no POC folder. | `csevals selftest -k "metrics or parity"` → 10 passed: the quiz pack equals the POC snapshot (7 metrics, classes, names, steps word for word, judge inputs, 0.75) and our judge is in all 6 judged ones; a replayed quiz becomes 45 turns as in the POC's runs; a knowledge chat's citations become `retrieval_context`; Tool use scores 1 and 0 with the POC's reason; DeepEval's own `evaluate()` scores a quiz test case offline. Eight breaks on purpose (code and the rubric text) each make a test fail. | 2, 3 |
| A11 ✔ | `runner.py`, `triage.py`, `results.py`, `history.py`: share/private split, transcript path + sha256 only. Found in A10: DeepEval's `evaluate()` prints the chat turns, so runs switch its printing off; its Windows file lock wants the `pywin32` extra (not installed), so each worker gets its own DeepEval folder. Done 2026-12-23: `--replay` plays each case's recording (`agents\<agent>\recordings\<case_id>.json`) as it happened, and uses the judge scores saved in it (`judged`), so an offline run calls nothing; without saved scores only Tool use is scored, and a missing recording is a setup `error`. The quiz example's three recordings are the POC's saved 19 Nov run (the baseline, K7) turned into masked activities; the POC kept only which tools started, so `tool_outcome` left the example's cases (a live run can add it back; its tests bring their own data). `scoring.py` runs DeepEval with printing off and metric errors kept; `triage.py` (K5) and the status order of §5.8; `results.py` writes `share\results`, `share\traces` (agent words left out when `share_chat_text = false`) and `private\chats`, `private\traces`, `private\judge_calls`, all masked, with test users' names hidden (`mask_names_from`); `history.py` adds each result to `history\results.jsonl`. A minimal `csevals run <folder> --replay` (all cases once, exit 1 if any case did not pass); A12 adds selection, repeats, workers and exit codes. | `csevals run examples\quiz --replay` → 3 results + 3 masked traces: S1 fail (`no_card_after`: the "Retry?" card written into the text, open question 14), S2 pass (needs review, 0.9), S3 fail (`no_card_after`, likely defect); `csevals selftest -k "runner or triage"` → 9 passed, including S3's 19 Nov scores → likely defect ("even though", "misstated", "should have") → fail when the case is critical, pass when it is major. Eight breaks on purpose each make a test fail. | 2, 5, 6 |
| A12 ✔ | `pytest_cases.py` + `cli.py run`: selection (`--agent`, `--case`, `--rubric`), repeats, xfail(strict, raises=EvalFailure), flaky label, run id across `-n` workers, exit codes. Done 2026-12-23: `cli_run.py` (the `run` command: options, the live switch, pytest, then flaky labels, history and the printed lines), `selection.py` (cases chosen by `--agent`, `--case` (both can repeat) and `--rubric`, one item per repeat, like `quiz-S1-r2`) and `pytest_cases.py` (one test per item, made by pytest's `pytest_generate_tests` hook, a plain function instead of a decorator). A known defect is a strict xfail with `raises=AssertionError`, so no `EvalFailure` class is needed (K11); an error is not taken for the known defect. The project, run id and choices reach every worker through `CSEVALS_*` environment variables, so all workers write into one run; pytest gets the run's own settings file (`private\pytest.ini`) and temp folder (`--basetemp` in `private\`), which also avoids this computer's locked system temp folder. `--replay` is the default; `--live` needs `CSEVALS_LIVE=1` and, until the transports (B1, B4), says live runs arrive with those steps. Exit codes: 0 every case passed (or failed as a known defect), 1 a case did not pass, 2 a mistake in what was asked (B6 adds 3 to 5). | `csevals run examples\quiz --replay --case S1` → exactly 1 case; `csevals run examples\quiz --live` without `CSEVALS_LIVE=1` → exit 2 "live runs need CSEVALS_LIVE=1"; `csevals selftest -k cli_run` → 9 passed (also known defects as xfail and xpass, repeats, the flaky rule, `-n 2` into one run, choices that match nothing). Eight breaks on purpose each make a test fail. | 7 |
| A13 ✔ | `report.py`, `junit.py`: summary.md, report.html (run, rubric, trend), junit.xml, trend.csv. Done 2026-12-23, in four files to stay under about 150 lines each: `report.py` (writes the three reports into `share\`; `csevals run` also saves what the run was in `share\run.json` and adds a row to `history\trend.csv`), `report_summary.py` (summary.md, also printed after a run: what ran, the counts, what failed and why with the judge's words around a likely defect's critical phrase, what needs review, the trend), `report_html.py` (a case × check/metric table, a table per rubric, then each case's checks, scores, judge reasons (cut to 400 characters; the result file keeps all of it), tools and citations and a link to its timeline, and the last 10 runs; every text is masked first, then escaped) and `junit.py` (one test per case and repeat: fail and xpass are failures, error an error, xfail skipped; scores, triage, transport and trace as properties). `csevals report <run folder>` writes the reports again (`runs\latest` means the newest run). Judge cost and credits stay empty until judge prices are settled (open question 7); the sign-in property arrives with the sign-in steps (B1–B5). Found on the way: on Windows, printing into a pipe (like a pipeline's log) stopped with an error on characters such as "→", so csevals now prints "?" for those; and two runs started in the same second in one process (only the framework's own tests do that) shared one cached project, so `pytest_cases.py` now keys it by project folder and run id. | `csevals run examples\quiz` → the summary printed, and `share\summary.md`, `report.html`, `junit.xml`, `run.json` and a trend row written; `csevals report examples\quiz\runs\latest` → the three reports written again, exit 0; `csevals selftest -k "report or console or same_second"` → 9 passed: the HTML is escaped ("Leadership &amp; Culture"; a GUID becomes `&lt;id-1&gt;`), nothing is unmasked, none of the transcripts' 2,448 lines over 80 characters is in any report, the JUnit parses (3 tests, 2 failures; a known defect is skipped; error and xpass shown), the pass rate counts known defects, `runs\latest` picks the newest run. Fifteen breaks on purpose each make a test fail. | 6 |
| A14 ✔ | `dataverse.py`, `side_effects.py`: GET-only checks and the transcript-table check (fake HTTP). Done 2026-12-23, in four files to stay under about 150 lines each: `dataverse.py` (sign-in for the address in `side_effects.toml`, and `read_rows`: one GET to the Web API v9.2; a refused read names the table and gives Dataverse's own message), `side_effects.py` (finds the test learner once per run, `learner_values`, then runs a case's `[[check]]`s for that case's own time window, `check_case`; a check can save its first row for the next ones, like `{attempt.contoso_assessmenttakenid}`, and a check whose row is missing is `invalid`; the transcript check reads one chat's `conversationtranscript` rows and checks which kinds of activity were recorded), `side_effect_rules.py` (`rows`, `not_null`, and `balanced`: the POC's shuffled-answer-key rule for any column) and `validate_side_effects.py` (`csevals check` refuses a query that does not keep to one case's rows: the POC read any learner's newest attempts). The azure-identity sign-in of the judges moved to `credentials.py`, so Dataverse code never imports DeepEval; on a laptop a `tenant_id` picks that tenant's Azure CLI account, as the POC's Dataverse test does. The quiz example has its `side_effects.toml` (§5.6: the POC's two Dataverse checks, with its `.env` names `DATAVERSE_URL` and `COPILOTSTUDIOAGENT__TENANTID`), and `csevals check` counts side-effect checks. Not wired into runs yet: replay has no Dataverse data, so the checks run after each live chat from C1 (sign in and find the learner once, check each case whose journey is listed, a read that fails is a setup error). The case window has no clock margin; C1 will show if one is needed. Which topic fired and the CSAT score wait for a real transcript (D2); `csevals audit` has no step yet (proposed for D2). | `csevals selftest -k side_effects` → 12 passed: a fake Dataverse refuses anything but GET, and `dataverse.py` holds one `requests.get` and no other request; the attempts query carries the learner filter and the case window (`createdon ge 2026-12-23T10:15:00Z and createdon le 2026-12-23T10:16:30Z`), and the answer-key query the attempt it found; no attempt → fail, and the answer key `invalid`; an empty score → fail; the POC's shuffle rule (3 in a row, 5 of one letter, nothing saved); a missing or doubled test user, and a refused read, are plain errors; the transcript check reads every row of one chat. `csevals check examples\quiz` → `OK: 1 agent, 3 cases, 1 journey, 7 metrics, 2 side-effect checks`. Twenty breaks on purpose each make a test fail. | 5 |
| A15 ✔ | Built-in parity pack: `quality.py` (answer quality with its four criteria, meaning match, labels, language check — DeepEval metric classes using our judge), `similarity.py` (word-count cosine text match), `safety.py` (Azure AI Content Safety REST, Entra ID, judged fallback); `invalid` status when a method lacks its input. Done 2026-12-23, in six files to stay under about 150 lines each: `quality.py` (Answer quality: the judge marks each of the four criteria met or not, each with a reason; the score is the share met, and `pass_score` is 100 unless the rubric says otherwise, because the built-in method calls an answer high quality only when it meets all four), `meaning.py` (Meaning match: the last answer against `expected_answer`, 0–100, passing at 50 unless the rubric's `pass_score` or the case's `meaning_match_min` says otherwise, and 0 when the languages differ; Language for `expect_language`), `labels.py` (Custom: the rubric's instructions and labels, one label chosen; a label the judge makes up is a judge error), `safety.py` (Azure AI Content Safety `text:analyze`, api-version 2024-09-01, `EightSeverityLevels`, Entra ID with the same `auth` settings as judges, 10,000 characters per call; without an endpoint our judge rates the same 0–7 scale), `similarity.py` (Exact match and Text match in plain code; Exact match was listed under A8, but it needs `expected_answer` like Text match, so both are here) and `judge_forms.py` (the forms the judge fills in, and the chat as the judge reads it). Each judge question is written out word for word in its file and saved with every call. Invalid: a metric whose reason starts with "Invalid:" has no score and does not fail the case (Meaning match without `expected_answer`, Content safety with no chatbot message, and Tool use without tools, which used to fail); Exact and Text match are `invalid` without `expected_answer`; the report and JUnit show "invalid". Answer quality and Custom need only the chat, so, as in the built-in method, they have no invalid case. Found on the way: DeepEval copies each metric by calling `__init__` with the attributes of the same names, so the arguments keep their names; and a new process that finds DeepEval's single-answer cache files stops on Windows (a shared file lock needs pywin32), so `scoring.py` no longer writes that cache (DeepEval's own run files are not written either; csevals never used them). `locale` is sent with the chat by the live transports (B1, B4). | `csevals selftest -k parity` → 21 passed: Exact and Text match pass, fail and are invalid without an expected answer; Text match is the same every time (word order, case and punctuation don't count; 0.68 for a worked example); Answer quality counts the criteria met; Meaning match passes at its pass score, fails in another language, and is invalid (and not judged) without an expected answer; Custom passes on a pass label, fails on the others, and a made-up label is a judge error; Content safety is called through a fake HTTP layer with the right body (`EightSeverityLevels`, the categories), a level equal to `max_severity` passes and a higher one fails, long messages go in 10,000-character pieces, an empty chat is invalid, and without an endpoint the judge rates it; wrong `pass_score`, `max_severity` and `auth` settings are named. Twenty-nine breaks on purpose each make a test fail. | G8, 3 |
| A16 ✔ | `builtin_csv.py`: export our results in the built-in evaluation's CSV columns; import a built-in export into our report and trend. Done 2026-12-23: `builtin_csv.py` (the export: one row per case result, then for each check and metric `testMethodType_N`, `result_N` (Pass, Fail, Invalid or Error), `passingScore_N` (a metric's threshold × 100) and `explanation_N`; our checks and metrics that are built-in methods get the names of Microsoft's MetricType list in the Power Platform API (`expect_text_all` → AllKeywordMatch, `expect_text_any` → AnyKeywordMatch, `expect_exact` → ExactMatch, `text_match_min` → TextSimilarity, `tools_all`, `tools_any` and Tool use → CapabilityUse, Answer quality → GeneralQuality, Meaning match → CompareMeaning) and the others keep their own names; `actualResponse` comes from the shared trace, so it follows `share_chat_text`), `builtin_import.py` (reads an export, with or without Excel's byte order mark; each row becomes a result for the agent "builtin", cases Q1, Q2, …, one grade per method; a Fail fails the case, an Error makes it an error and wins over a Fail, an Invalid does not fail) and `cli_report.py` (the `report` command, moved out of `cli.py`: `--format builtin-csv` writes `share\builtin.csv`; `csevals report <project> --import <file.csv>` makes a run `<time>-builtin` with its results, a short question-and-answer trace (the answer whole only in `private\`), the three reports, history and a trend row whose judge is "Copilot Studio built-in evaluation"). Each result now keeps its `question` (the case's message, or a journey's title) and `expected_answer` (§5.8); runs from before keep their case id as the question. The export file's format is from the Copilot Studio plugin's notes and Microsoft's export description; no real export was available, so the import is tested on a made-up file in those columns. | `csevals report examples\quiz\runs\latest --format builtin-csv` → `share\builtin.csv` with `question, expectedResponse, actualResponse, testMethodType_1, result_1, passingScore_1, explanation_1, …`, 10 methods per quiz case; `csevals selftest -k builtin` → 7 passed: the export's columns, names and privacy, an export read back gives csevals's own verdicts (S1 fail, S2 pass, S3 fail), the made-up export imports into a run, its reports and the trend (pass, fail, pass with an Invalid, error), Error wins over Fail, short rows are filled up to the header, wrong options and files are refused. Eighteen breaks on purpose each make a test fail. | G8, 6 |

**Phase B — transports and sign-in, offline with fakes**

| # | Change | Prove it | Req |
|---|---|---|---|
| B1 ✔ | `transport_sdk.py`: plain functions around `CopilotClient` (fresh settings per chat, connection string, clouds, prebuilt, per-turn timeout, error kinds, retry only when opening a chat, `received_ms` on each reply for the trace's timings). Done 2026-12-23: `start(connection, token, locale)` and `send(chat, activity, timeout_s)`, like the replay transport; `connection_settings` builds new `ConnectionSettings` for every chat from `[connection]` (environment + schema name, or `connection_url`; `cloud`; `agent_type`; the new `custom_cloud` for `cloud = "Other"`), and `token_scope` gives the token scope B2 signs in for. The client's async stream is read with `asyncio.run` in one place, with `asyncio.wait_for` as the turn timeout (`turn_timeout_s`, default 120, or the step's `timeout_s`). Activities become dictionaries with the agent's own names (`replyToId`, …) plus `received_ms`; the masked lesson 3 recording, turned into SDK activities and back, gives the very same trace. The case's `locale` goes into the `StartRequest`, which always sets the greeting switch (the client leaves out unset fields). The conversation id comes from the greeting, or else from the client (agents without a greeting). Problems are RuntimeErrors whose text starts with their kind: `sign-in` (401, 403), `not found` (404, 405), `throttled` (429), `service` (5xx), `refused` (other 4xx), `timeout`, `connection`; the client gives its status only inside its message, so it is read from there. Opening a chat is tried up to 3 times (after 5 and 15 s) on throttled, service, timeout and connection problems; a send is never repeated. A journey now ends as an `error` (not `failed`) on a RuntimeError, keeping its turns so far. The client can't listen without sending, so `csevals check` refuses `wait_for_text` steps for `agents_sdk` agents (Direct Line can wait, B4). Wiring live chats into `csevals run` comes with B2 (the token) and C1. | `csevals selftest -k transport_sdk` → 13 passed: two chats get their own settings, and the address the first one discovers is not carried into the second; an error on turn 3 is not sent again (start, send, send, send); opening is tried again after 503 and 429 but not after 401, and gives up after three tries; a slow turn stops with `timeout`; the locale and greeting switch go out with the start; the conversation id comes from the client without a greeting; the trace is the same as the recording's; a journey reports a refused sign-in as an error; settings follow `agent.toml` (Prod and Gov scopes, prebuilt, connection string); every status has its kind; `csevals check` names `cloud = "Other"` without `custom_cloud` and `wait_for_text` on the Agents SDK. Nineteen breaks on purpose each make a test fail. | 1 |
| B2 ✔ | `auth_user.py` + `csevals signin`: device code, browser, cached; account chosen by user name; cache per project/agent/user; nothing printed but the device-code message. Done 2026-12-23: `get_token(agent, project folder, scope, may_ask)` uses the saved sign-in of the `[auth] user`, found by user name in any letter case (the POC took the first account in the cache). With `may_ask` (csevals signin, and later B6's preflight in the main process) it signs in anew: a device code for `user_device_code` and `user_cached`, printing only Microsoft's message and flushing it so a pipeline log shows it at once; a browser window suggesting the test user for `user_browser`. A sign-in with another account is refused and removed from the cache, and a failed sign-in gives MSAL's own reason. pytest workers never ask (they can't show a device code), so `csevals run` will sign in before it starts them (B6, C1). The cache is msal-extensions' encrypted file (DPAPI on Windows), one per project, agent and user, named by a sha256 fingerprint so no e-mail address shows, in `%LOCALAPPDATA%\csevals\sign-ins` (elsewhere `~/.csevals`). Sign-in hosts: Prod, FirstRelease and Gov → login.microsoftonline.com; High and DoD → login.microsoftonline.us; Mooncake → login.partner.microsoftonline.cn; other clouds give the new `[auth] authority_host`. `csevals signin <project> [--agent A]` reads the project's `.env` (A2's `load_env_file`, which nothing called until now; a pipeline's own variables win), signs in each agent that uses a user method, skips app sign-ins, and exits 3 on a sign-in problem (B6's code). `csevals check`: user methods need `tenant_id`, `client_id` and `user`; other clouds need `authority_host`. | `csevals selftest -k auth_user` → 14 passed: the test user's saved sign-in is used even when another account signed in first; a run never asks without a saved sign-in; a device-code sign-in prints only Microsoft's message (no token, no user name); another account is refused and forgotten; the browser suggests the test user, and other letter case is the same user; `user_cached` signs in with a device code only when asked; MSAL's reason for a failed sign-in; one cache file per project, agent and user, with no e-mail in its name; the sign-in host follows the cloud; `csevals signin` saves the sign-in, reads a project's `.env`, exits 3 for another account and 2 for an unknown agent, and skips app sign-ins; `csevals check` names missing settings. The real encrypted cache was built and read on this computer (empty, no network). Eighteen breaks on purpose each make a test fail. | 7 |
| B3 ✔ | `auth_app.py`: secret, certificate, managed identity, workload identity, Azure Pipelines (azure-identity). `csevals doctor` names the credential it would use. Done 2026-12-23: `auth_app.credential_of(agent)` and `get_token(agent, scope)`: `app_secret` → ClientSecretCredential (the secret hidden from all output), `app_certificate` → CertificateCredential (`certificate` names a PEM file with the private key), `app_managed_identity` → ManagedIdentityCredential (user-assigned when `client_id` is given), `app_workload_identity` → WorkloadIdentityCredential (its token file is named by AZURE_FEDERATED_TOKEN_FILE), `app_azure_pipelines` → AzurePipelinesCredential (with SYSTEM_ACCESSTOKEN, hidden). `credentials.py`, which already built the judges' and Dataverse's credentials (A14), now builds these too, so one file builds every azure-identity credential; building one calls nothing. A refused sign-in is a RuntimeError with the first line of azure-identity's reason. `csevals check` names the settings each sign-in method needs (`METHOD_NEEDS`). `csevals doctor <project>` reads the project's `.env`, then prints the versions (csevals, Python, deepeval, the Copilot Studio client, msal, azure-identity); each agent's transport and sign-in, with the credential it means and what the app registration needs; the side effects' and the judge's sign-ins; and for every variable the project names (plus SYSTEM_ACCESSTOKEN or AZURE_FEDERATED_TOKEN_FILE, which some sign-ins read by themselves) only "set" or "not set", each counted once. It exits 0 when all are set and 3 otherwise (B6's code); on the quiz example in this shell, 7 are not set. `examples\faq` doesn't exist yet (E2), so the "prints no secret" proof uses a copy of the quiz example that signs in with an app secret. `cli.main` now finds its commands in a small table. | `csevals selftest -k auth_app` → 10 passed: secret, managed identity, workload identity and Azure Pipelines build the real azure-identity credentials from made-up values; all five get the right values (tenant, client, secret, certificate path, service connection, pipeline token); the secret and the pipeline token are hidden; a token, or azure-identity's reason in one line; `csevals check` names what each app method needs; `csevals doctor` names ClientSecretCredential and the permission, says only set or not set, counts a variable named twice once, reads `.env`, lists SYSTEM_ACCESSTOKEN for Azure Pipelines, and never prints a value. Fifteen breaks on purpose each make a test fail. | 7 |
| B4 ✔ | `transport_directline.py`: token endpoint, secret → token, region host, start, send, poll with watermark, token refresh, retries on GET only, `wait` for `wait_for_text` steps, `received_ms` on each reply. Done 2026-12-23: `start(connection, auth, locale)`, `send(chat, activity, timeout_s)` and `wait(chat, text, timeout_s)`, like the other transports, with plain `requests` calls in `directline_http.py`. The token comes from `[connection] token_endpoint` (a plain GET, with no token) for `directline_token_endpoint`, or from `POST /v3/directline/tokens/generate` with the `[auth] secret` for `directline_secret`, so the secret is sent once. It is refreshed (`POST /v3/directline/tokens/refresh`) when half its life is over, because an expired token can't be. `region = "auto"` asks the token endpoint's environment for its `regionalchannelsettings`, as Microsoft's web chat sample does; a named region (like `europe.directline.botframework.com`) is used as it is; otherwise the global host. A chat starts with the `startConversation` event (`channelData.postBack`); every activity goes as the test user `dl_csevals_test_user`, in the case's locale. Replies are polled with a one-second pause before every poll and with the watermark (an answer without one keeps the old one), leaving out our own activities and any activity seen before. Direct Line has no "last reply" signal (Microsoft's Direct Line performance-testing guidance), so a turn ends when a reply whose `replyToId` is the id of what was sent has come and the agent has then been quiet for `quiet_s` (new `[connection]` setting, default 3 s), or at once on `endOfConversation`; a send past its timeout stops with `timeout`. For the greeting any reply counts, and an agent without a greeting starts with an empty one after `turn_timeout_s`. Ending the chat ourselves is `quiet_s` of listening, because nothing answers it. `wait` ends once a reply says the text (any letter case) and the agent is quiet, or at its timeout with whatever came, and then the step fails. GETs are tried up to 4 times after 429 or 5xx (waiting as long as `Retry-After` asks, else 2 s) or a lost connection; POSTs never are. Problems have B1's kinds (`transport_problems.py`, now shared by both transports) plus the start of Direct Line's answer (like `TokenExpired`). Direct Line tokens and conversation ids look like neither sign-in tokens nor GUIDs, so masking is told to hide them. `csevals check`: transport `directline` needs a `directline_*` method and the other way round; `directline_token_endpoint` needs `token_endpoint`; `directline_secret` needs `secret`; `region = "auto"` needs `token_endpoint`. `csevals run --live` now says that live runs are joined up in C1. `examples\faq` doesn't exist yet (E2), so this step is proved offline only; the first live Direct Line runs are D2's. | `csevals selftest -k directline` → 11 passed: a chat through the token endpoint in the agent's region (greeting, two replies at 1000 and 2000 ms, our own message left out, the turn over 3 quiet seconds after the last reply, a named region used as it is); a secret swapped for a token, then hidden with the token and the conversation id; a poll tried again after 429 (waiting Retry-After's 5 s) and after a lost connection (2 s), given up after four 503s and never tried again after 404; a send that fails with 500 is not sent again; tokens of 60 s refreshed at half their life, twice, in a 70-second turn, and never refused; a late reply to turn 1 does not end turn 2; `endOfConversation` ends a turn at once, and our own end is 3 s of listening; nothing is read twice when a poll comes back from the start, the watermark is kept, and `quiet_s` is used; a turn with no answer stops at its timeout, and an agent without a greeting starts with an empty one; a journey's `wait_for_text` gets a later reply in another letter case, and a wait that hears nothing fails its step; `csevals check` names what Direct Line needs. The fake service refuses polls less than a second apart and expired tokens. B1's 13 tests still pass. Thirty-seven breaks on purpose each make a test fail. | 1 |
| B5 ✔ | `sign_in.py`: SSO token exchange (invoke `signin/tokenExchange`) and manual sign-in prompt. Done 2026-12-23: a journey's `sign_in` step answers the sign-in card (OAuth or sign-in card) in the latest reply the way `[auth] sign_in` says. `sso`: the card's `tokenExchangeResource.uri` must be the agent's own Token exchange URL (`[auth] sso_scope`), or csevals sends no token at all; then the invoke `signin/tokenExchange` goes out with the card's `id`, `connectionName` and the test user's token, as in Microsoft's SSO sample, and the agent's next replies are the step's turn. A failed exchange (an error answer to the invoke) is an `error`, as is a card for another address; a reply without a sign-in card, or a card without `tokenExchangeResource`, fails the step. `token_post` (generic OAuth): the token in the new `[auth] sso_token` is posted to the card's `tokenPostResource.sasUrl`, and the agent's replies are read like a wait. `manual`: prints the card's sign-in link, asks for the validation code and sends it as a message; with no keyboard (a pipeline, parallel workers, pytest's captured input: `isatty()` is False) it stops with an `error` at once. `sign_in.chat_sign_in(agent, project_folder)` makes what a chat's steps need: for `sso` the token from the saved sign-in only (never asking), signed in with the test client app (`sso_tenant_id`, `sso_client_id`) instead of the agent's own app; for `token_post` the secret token. C1 puts it into each live Direct Line chat as `chat["sign_in"]` (runs replay recordings directly, so they never sign in). `csevals signin` now also signs in the test user of an `sso` agent, for its Token exchange URL. Each Direct Line chat is now a new test user (`dl_csevals_` and 16 random hex digits), because an agent remembers a sign-in per user id and every chat must start signed out. Hidden from everything saved: the SSO token and the provider token (masking is told), the typed validation code, and any card's `sasUrl` (dropped like `aadObjectId`). `csevals check`: `sign_in` needs transport `directline`; `sso` needs `sso_tenant_id`, `sso_client_id`, `sso_scope`, `user` (and `authority_host` outside the known clouds); `token_post` needs `sso_token` (as `env:`); a journey's `sign_in` step must equal the agent's `[auth] sign_in`. `csevals doctor` says how an agent's sign-in cards are answered. The agent sign-in checks moved into `validate_sign_in.py`, and `run_step` now finds each step's function in a small table. Test copies of the quiz example leave out `.env`, so its secrets are never copied once you add it (C1). Manual sign-in in a live `csevals run` also needs pytest without workers and without capturing input; that is joined up with C1 and D6, and B6's preflight refuses `manual` up front when unattended. | `csevals selftest -k sign_in` → 25 passed (11 new, over the fake Direct Line service and a fake MSAL): an SSO card answered with exactly the invoke `signin/tokenExchange` {id, connectionName, token} from the chat's test user, then the agent's answer; no token for a card that names another address; a failed exchange (412) is an error; no card, or a card without SSO, fails the step; `token_post` posts the token to the secure address, reads the answer, and the address is dropped from saved data; `manual` refuses to run unattended, and with a person sends the typed code (hidden) after showing the link; the SSO token comes silently from the test client app's saved sign-in for the Token exchange URL and is hidden, and without a saved sign-in nobody is asked; `token_post` and `manual` need no saved sign-in; `csevals check`, `signin` and `doctor` on a copy of the quiz example turned into an SSO agent (signed in with the test client app for the Token exchange URL); `csevals check` names what sign-in cards need and a journey step that doesn't match. Thirty breaks on purpose each make a test fail. | 1, 7 |
| B6 ✔ | Preflight for every method + error taxonomy and exit codes (0 pass, 1 failures, 2 config, 3 sign-in/preflight, 4 transport, 5 budget). Done 2026-12-23: `exit_codes.py` names the codes and one rule for several problems: 2 to 5 come first, in that order, then 1 (with a broken setup or service the results can't be trusted). `preflight.preflight(loaded, attended)` checks, without opening a chat or calling a judge's model: every variable the project uses is set (the agents', side effects' and judge's `env:` names, plus `SYSTEM_ACCESSTOKEN` or `AZURE_FEDERATED_TOKEN_FILE` that a sign-in reads by itself; each once) → 3, and nothing else is tried until they are; each agent's sign-in gives a token by its method (MSAL's saved sign-in, asked for now only with a person at the keyboard and never for `user_cached`; azure-identity for `app_*`; a Direct Line token from the token endpoint or the secret, which opens no conversation) → 3, or 4 when a service can't be reached (the problem's kind, `transport_problems.kind_of`); an SSO agent's saved sign-in (never asked for) and `manual` only with a person and no workers → 3; the judge's settings (A9's checks, moved with the Foundry and Azure OpenAI scopes into `judge_preflight.py`, which loads no DeepEval) and its sign-in token from Entra ID → 3; `[judge] max_tokens_per_run` set → 5. `csevals check <project> --preflight` runs it after the file checks (exit 2 when they fail) and reads the project's `.env`; `csevals run --live` runs it before the run starts (with `-n` nobody is asked to sign in), then still stops with C1's message. A finished run's exit code now comes from its results (`exit_codes.run_code`): a journey ended by a transport problem keeps the problem's kind, so its exit reason is `sign-in error` (3) or `transport error` (4) instead of `setup error` (2, as for `abort_if_text` or a missing recording, which now gives 2 instead of 1); `throttled` and `judge error` give 4; a judge stopped by the spent token budget gives the new exit reason `budget` (5); pytest's own problems give 2. `csevals doctor` and `signin` use the same codes; the variable lists moved into `variables.py`, shared by doctor and the preflight. | `csevals selftest -k preflight` → 19 passed (13 new, with fake MSAL, azure-identity and Direct Line; a guard fails any test that opens a chat): a ready copy of the quiz example passes, and `csevals run --live` gets past it; variables not set give 3, each once (the tenant is named twice), before any sign-in and before a run folder exists, and a project `.env` fixes them; a sign-in to a judge with Azure Pipelines needs `SYSTEM_ACCESSTOKEN`; a user sign-in that isn't saved gives 3 unattended, is asked for with a person, and `user_cached` never asks; a refused app secret and a refused judge sign-in give 3 with azure-identity's first line; a Direct Line token endpoint failing four times gives 4 and a wrong Direct Line secret 3, with no conversation opened; manual sign-in unattended and SSO without a saved sign-in give 3; no token budget gives 5; a mistake in the files gives 2 before the preflight starts; the order of codes; each error reason's code; the kind of a transport problem decides `sign-in error` or `transport error`; a spent budget is `budget`, not `judge error`; a replayed case without a recording gives 2. Thirty-one breaks on purpose each make a test fail. | 7 |

**Phase C — first live step**

| # | Change | Prove it | Req |
|---|---|---|---|
| C1 ✔ | Reproduce the POC's 3-session result with `examples\quiz` (Agents SDK, delegated) and compare with the saved 19 Nov run; Dataverse read-back for this run. Code done 2026-12-23: `csevals run --live` runs the preflight, then pytest with `CSEVALS_MODE=live`. `live_chat.play_live(agent, case, project folder)` opens a chat by the agent's transport (Agents SDK: the test user's saved sign-in, never asked for in a worker, or the app's token; Direct Line: its token, with `chat["sign_in"]` for sign-in cards), in the case's `locale`, and runs the case's journey (its own, else its one `message` as a one-step journey, else the default) with a random seed kept in the journey's result; a chat that can't open is an error with its problem's kind. The runner scores the chat with the project's judge (`judges.make_judge` in each worker) and reads back Dataverse (`side_effects.case_grades`: for the journeys `side_effects.toml` names, in the chat's own time window plus a minute for a save that ends just after it; when Dataverse can't be read, one `invalid` grade says why). Results record the transport; `run.json` says `mode = "live"`. The preflight also checks the side effects' Dataverse sign-in. Not yet: manual sign-in inside a live run (pytest captures input; D6), and Dataverse windows with parallel workers sharing one test user (D8). Offline proof: `csevals selftest -k live_run` → 8 passed, 5 of them new in `test_live_run.py` (a fake Agents SDK client plays the recorded Session 1 quiz; fake MSAL, judge scoring and Dataverse): the run chats as the saved test user, sends the journey, is scored by the project's judge, reads back the attempt and answer key, and exits 0; a refused chat exits 3 and a failed turn 4; a worker never asks anyone to sign in; a one-message case over Direct Line in the case's locale, with no Dataverse read-back; the read-back's time window. Twenty-one breaks on purpose each make a test fail. First live run (2026-12-23, `20261223-173314-quiz`, exit 4): the three chats, their checks (`no_card_after` failed for S1 and S3 as on 19 Nov, passed for S2; `tools_all` passed) and the Dataverse read-backs (one attempt and a shuffled key each) all worked, but every judge call failed. The Azure CLI's default account was the agent's tenant after `az login --tenant`, while the judge's Foundry resource is in another tenant (fix: `az account set` to the judge's subscription; Dataverse picks the agent tenant's account by its id). Also, one judge per worker broke from the second case on, because its asyncio semaphore stayed bound to the first case's event loop. A new judge is now made for each case, as in the POC. DeepEval's " (audio: …)" suffix on a judge's name is now trimmed. The preflight now also asks the judge's service for its list of models (`GET <url>/openai/v1/models`, which uses no tokens) with the judge's own sign-in, so a token from the wrong tenant stops the run with exit 3 before any chat (5xx or no connection: 4). Second live run (`20261223-174626-quiz`, exit 4): the judge scored (698,010 tokens), but DeepEval cancelled Knowledge Retention in all three cases at its own per-metric time limit (about 3 minutes); the POC had raised it to 1200 s in its `.env`. That is now the project setting `[judge] metric_timeout_s` (the quiz example: 1200), which csevals hands to DeepEval as `DEEPEVAL_PER_TASK_TIMEOUT_SECONDS_OVERRIDE`. Tests now take out again any variable a test sets (`run_helpers.forget_after_test`), so `.env` values no longer leak into later tests. Compared with 19 Nov, the second run's 6 scored metrics agree on pass or fail in all 18 pairs, with nearly the same scores (S3's quiz flow 0.8 → 0.9, role adherence 0.97 → 1.0); every case judged for exactly 180 s, DeepEval's old limit. Every chat had 15 exchanges and 30 messages, as on 19 Nov (the "~45 messages" estimate counted differently), `StartSessionAssessment` started and finished, and each saved one attempt with a shuffled key. `no_card_after` varies with the agent's retry offer (open question 14). Third live run (`20261223-184650-quiz`, exit 0, done 2026-12-23): **3 of 3 passed** in 14.4 min with 727,793 of 3,000,000 judge tokens, and **all 21 metric results (3 cases × 7 metrics, the POC's names, pass mark 0.75) agree with 19 Nov on pass or fail**: quiz flow 0.9 / 0.9 / 0.9 (19 Nov 0.9 / 0.9 / 0.8), knowledge retention 1.0 everywhere (19 Nov S3 0.96), role adherence 1.0 everywhere (19 Nov S3 0.97), the rest 1.0 as on 19 Nov. Judging took 190–205 s per case, just over DeepEval's old 180 s limit. `StartSessionAssessment` started and finished in every chat, three attempts were saved with shuffled answer keys, each chat had 15 exchanges and 30 messages as on 19 Nov, and the reports and trend were written. The one difference: `no_card_after` passed for all three (no retry card this time), where 19 Nov failed S1 and S3 (open question 14). Milestone M1 is complete. | In your own terminal: `csevals signin examples\quiz` · `csevals check examples\quiz --preflight` · `$env:CSEVALS_LIVE = "1"` · `csevals run examples\quiz --live` → 3 cases × 7 metrics with POC names and thresholds, same pass/fail per metric as the baseline, ~45 messages per chat, `StartSessionAssessment` started and finished; 3 attempts saved for the test learner; report and trend written | 1–5 |

**Phase D — every pattern and built-in feature, live** (each needs a test agent, decision K13)

| # | Change | Prove it | Req |
|---|---|---|---|
| D0 ✔ | `docs\test-agents.md`: what you set up by hand for the five sample agents of the phase D plan (approved 2026-12-24), all in the quiz agent's environment and in one solution, `CSE sample agents` (publisher prefix `cse`): CSE-Policy (standard harness, generative, knowledge, Direct Line token endpoint), CSE-Classic (standard, classic topics, token endpoint), CSE-Orders (standard, generative, tools and a `cse_ticket` table, Direct Line secret), CSE-Secure (Authenticate manually, Entra ID v2 with client secrets and SSO: two app registrations), CSE-Copilot (Microsoft Copilot harness, No authentication, shared with an app that has the application permission and a certificate). Each lists its portal and Entra ID steps and its `.env` names. `docs\sample-agents.md` says what each agent contains (so it can be built again), what it proves and its cases. Written 2026-12-24, after checking the portal paths in Microsoft Learn; the cloned agent files stay outside the repo (`%USERPROFILE%\csevals-sample-agents\`), because they hold IDs. Done 2026-12-25: all five agents exist in the sample agents' environment, and `csevals doctor` resolves the transport and sign-in of every example project (policy, classic, orders, secure, copilot) with every variable set and nothing secret printed. | Per wave: you confirm the agent exists; `csevals doctor examples\<name>` shows its transport and sign-in resolved, with no secret printed | G2 |
| D1 ✔ | `csevals record`: chat once (any transport), save a masked recording and a draft cases row. Done 2026-12-24 (step 0 of the phase D plan): `csevals record <project> --live --message TEXT` (the chat gets a new case id like `rec-20261224-101500`) or `--case ID` (that case's own journey or message), with `--agent A` when a project has several agents; like a live run it needs `--live` and `CSEVALS_LIVE=1`. Before the chat it checks only that agent's variables and sign-in (`preflight.agent_problems`; with a person at the keyboard a missing user sign-in is asked for), plays the chat with `live_chat.play_live`, prints its timeline, and saves it masked as `agents\<agent>\recordings\<case id>.json`, exactly where `csevals run --replay` looks for that case's recording (a chat where the agent sent nothing is not saved). `drafts.py` adds a row to `agents\<agent>\draft_cases.csv` (masked, column names once) with what a plain check can test: greeting, quick replies, the first card heading, card inputs and buttons, the citation count and cited sites (or a file's name), tools, handoff, end of conversation, sign-in card, and `expect_no_error = no` after an On Error reply; a person adds what the agent's words must say. No draft journey: a one-message chat is a case's `message` column, and a longer chat is recorded from its case (`--case`), whose journey already exists. Exit codes as for a run: 0, 1 when a journey step failed, 2 to 4 for problems. `csevals signin` moved into `cli_signin.py` (to keep `cli.py` short) and `hide_names` into `masking.py` (record loads no DeepEval). Also for the sample agents: text checks and Exact and Text match read an HTML line break (`<br>`, `<br/>`, `<br />`) as a new line (CSE-Classic), and a side-effect `[[check]]` takes `wait_s` (§5.6; CSE-Orders' trigger). | `csevals selftest -k "record or side_effects or parity_text"`: a recorded case (Agents SDK) is saved masked (an e-mail, a GUID and the test user's name hidden) and replays with the same tool; one message over Direct Line gives a draft row (greeting, 1 citation from www.gov.uk, a quick reply) that passes on replay once "14 days" is added; nothing is sent without `--live` and `CSEVALS_LIVE=1`, with both or neither of `--message` and `--case`, with an unknown case or agent, with several agents and no `--agent`, or with a variable not set (3, no chat opened); a refused chat saves nothing (3), and a failed turn keeps the turns before it (4); a person at the keyboard is asked to sign in once; `wait_s` reads again until the rule holds (after 20 s) or gives up (30 s); lines joined by `<br />` pass Exact match. Forty-two breaks on purpose each make a test fail. The first live recording is wave 1's (CSE-Policy). | 1 |
| D2 ✔ | No-auth agent on Direct Line (token endpoint; the secret by `classic_secret` from D4, since CSE-Orders moved to the Agents SDK): built-in topic pack (greeting, fallback, escalate/handoff, end of conversation, multiple topics matched, reset, on error), cards and a slow tool, with CSE-Classic. Wave 2, 2026-12-24: at your request csevals' session created CSE-Classic itself, in an Edge window signed in as the environment's admin account (no password typed): the sample agents' environment, solution `CSE sample agents`, schema `cse_classic`. The new agent's Overview, Settings and Tools pages never loaded there (Copilot Studio's own calls for it failed with 404 and 405), so the settings went into YAML instead: Authentication None, classic orchestration (`GenerativeActionsEnabled` false; after the push the cloud keeps no recognizer entry, and "hours" gets the classic "did you mean" choice), no ungrounded answers, no web search, and Conversational boosting removed (a topic file has no off switch). The "CSE Slow job" agent flow (wait 20 s, answer `result`) was created through the Dataverse Web API in the solution, with the trigger and response shape (kind Skills, `modernflowtype` 1) copied from the agent flows already in the environment; the topic calls it, and the clone's `workflows` folder registers it with the agent (pushed with `--force` past the one expected "flow not found" error, which a pull and a new validation then cleared). Published from csevals' session with your OK; the token endpoint was written from its pattern (the Native app channel offers only a trial here). Recorded once: every chat as the spec says (greeting with 3 quick replies; the two-line text joined by `<br />`; "To clarify, did you mean:" Store hours, Support hours, None of these; the card and "Demo booked for Test User on 2026-12-31."; the slow job's result 17.6 s into the wait step; Fallback's default text; a handoff event; an end-of-conversation event; On Error with `ContentValidationError`; Start Over's Yes/No, then "What can I help you with?"). Live run `20261224-194739-classic`: **10 of 10 passed**, exit 0, 3.2 minutes, no judge. | `csevals run examples\classic --live` → all built-in rows pass or show as known defects | 3, 4 |
| D3 ✔ | Knowledge agent: citation checks + DeepEval retrieval-based metrics, with CSE-Policy. Wave 1, 2026-12-24: you created CSE-Policy from the Website Q&A template in the sample agents' environment (a Developer environment; the same environment, tenant and Dataverse as the quiz agent, checked by a script that printed only same or different), in the solution `CSE sample agents`. It was cloned outside the repo, then built: Allow ungrounded responses off (Web Search was already off), an in-text citation asked for on every statement (with ungrounded responses off, Copilot Studio holds back an uncited answer), and the template's set-up greeting replaced, because the role-adherence judge reads it. Validated (0 errors, 0 warnings) and pushed to the draft (exactly those three files). `examples\policy` has the cases P1–P4 from `docs\sample-agents.md` (`csevals check`: 1 agent, 4 cases, 6 metrics). Published; the token endpoint was written from its fixed pattern, because the Native app channel (formerly Mobile app) is premium in this trial tenant. The first recordings (`csevals record --case P1` to `P4`) found a Direct Line bug from B4: the service lists our own activities from the token's user id instead of the one we sent, so they slipped into the agent's replies and could end a slow greeting turn early. csevals now knows its own activities by the ids their POSTs got back, and the fake service lists them the same way as the real one (a new test: a slow greeting is not cut short; both old behaviours are caught). Recorded again: P1 to P3 answer with one gov.uk citation each, and P4 is blocked and gets Fallback's default message. Over Direct Line these chats carry no planner events (the knowledge search is not a tool call in the trace), which D4 must check for CSE-Orders. The cases now check `expect_fallback` (P4) and `max_turn_ms` 30000 (replies took 9 to 11 s); `csevals run examples\policy --replay` passes 4 of 4 (plain checks only). Draft rows from `csevals record` now also suggest `expect_fallback`. Live runs (judge sol, about 5 minutes and 36,000 to 46,000 judge tokens each): run 1 (`20261224-024032-policy`) passed 1 of 4. P1 failed only turn contextual relevancy (0.16): it scores how much of the retrieved text is about the question, and a website source returns a whole section of the page, so it was dropped as a pass/fail check (its answer scored 1.0 everywhere else). P3 failed answer quality on completeness, because the question didn't say the customer saw the shoes, so it now says they tried them on. P4 failed role adherence (0.5): a blocked answer goes to Fallback, which ignores the instructions' "suggest gov.uk", so Fallback's message now points to gov.uk, keeping its default first sentence for `expect_fallback` (pushed, and published from this session with your OK). Run 2 (`20261224-025504-policy`) passed 3 of 4: P1, P2 and P4 (role adherence 1.0). P3's answer this time added a claim the guide doesn't make (that shops may offer exchanges under their own policy): groundedness not met, citation faithfulness 0.0. The same question was clean in run 1, and Microsoft documents that turning off ungrounded responses doesn't stop the model mixing general knowledge into a grounded answer, so this is a varying agent fault that csevals caught, not a test fault. Proved: citations counted and named, and the retrieval-based metrics (turn and citation faithfulness) scored and telling a grounded answer (1.0) from an ungrounded one (0.0). P4 was recorded again with the new reply, so the four cases replay 4 of 4 offline. | `csevals run examples\policy --live` → citations counted and named; retrieval metrics scored | 3 |
| D4 ✔ | Tools agent: tool arguments and outcome; side effects; child and connected agents; Direct Line secret, with CSE-Orders. Done 2026-12-24/25 (wave 3). Direct Line sends no planner events (wave 1's recordings hold only messages), so CSE-Orders keeps **Authenticate with Microsoft** and is tested through the Agents SDK as the test user (the quiz's test client app and test user); the Direct Line secret moved to CSE-Classic (`classic_secret`). You created the empty agent in this app's browser pane (Agent (Standard), solution `CSE sample agents`, schema `cse_orders`); the rest needed no portal: the Ticket table (`cse_ticket`: Title, Order number, Category, Priority, Details) through the Dataverse Web API; the agent flows `CSE Get order status` and `CSE Create ticket` and the cloud flow `CSE Ticket priority` (High when urgent or Damaged), in the solution, their Dataverse steps through a new connection reference bound to the environment's existing Dataverse connection (no new connection or consent; checked with the Power Automate validator first; a test ticket got High in about 10 seconds); then the YAML (instructions, the two flows as tools the planner calls directly, a child agent Returns specialist, CSE-Policy as a connected agent, web search off), pushed (the first push answered 500 although everything was saved) and published. `csevals signin examples\orders` was finished in the browser pane with its device code. Recorded live: `GetOrderStatus` with `{"text": "1001"}` (an agent flow's argument keeps the flow's own input name), `ReturnsSpecialist` (Agent), `CSEPolicy` (Action) then a knowledge search, with a gov.uk citation, `CreateTicket` with text=1001 and text_1=Damaged, and a jailbreak blocked by Copilot Studio's content filter (`Error code: ContentFiltered`). `examples\orders`: six cases (an order's status, an unknown order, an urgent ticket whose row and priority are read back from Dataverse, returns to the child agent, UK law to the connected agent, the blocked jailbreak) and role adherence judged. The first live run gave 4/6: the judge sees only the chat, so it took the specialists' answers for the agent's own, and read the child agent's "Your refund will arrive within 5 working days" as breaking "never promise a refund". The role description now says that CSE-Orders passes its specialists' answers on; the child agent's wording was a real slip, fixed in the agent (refunds "once a return is accepted", never promised), pushed and published again. Final live run 6/6 (2.6 minutes, 11,688 judge tokens); replay 6/6. Also: a live run's preflight now checks only the agents of the chosen cases (`selection.chosen_agents_only`), so an agent of a project that isn't set up yet can't stop runs of the others. `classic_secret` (C2, C7) replays 2/2; its live run waits for CSE-Classic's Secret 1 in `examples\classic\.env` (this app's browser pane can't copy to the clipboard, and reading the secret off the page would put it in the conversation). | `csevals run examples\orders --live` → 6 passed: tools, arguments and outcomes from planner events; the `cse_ticket` row and its priority read back | 4, 5 |
| D5 | Microsoft Copilot harness agent with app-only sign-in (certificate locally, Azure Pipelines in CI), and a signed-in user, with CSE-Copilot. Signed-in user done 2026-12-25 (wave 5): `examples\copilot` entry `copilot_user` (Agents SDK, `user_device_code`) passed 3/3 live (C1 grounded answer with a citation, C2 the same question in French with `expect_language`, C3 the order-status workflow with `tools_all`, `tool_args` and `tool_outcome`; 7,664 judge tokens). This harness sends no planner events: it names each tool call in a `toolCall` entity on its progress (typing) activities, which `trace_tools.py` now reads, so the same tool checks work. App-only (`copilot_app`, `app_certificate`, the agent shared with the app): the token is right (role CopilotStudio.Copilots.Invoke, idtyp app), but the environment answers "App-only S2S access is not enabled for this environment" (405; the SDK's endpoint discovery says 404 AgentNotFoundOrAccessDenied). Microsoft: S2S needs an environment where it is available. The entry stays, its case switched off (`enabled = no`), until it is. | `csevals run examples\copilot --live` with `auth.method = "app_certificate"` → passes with no user | 7 |
| D6 ✔ | Manual-auth agent with SSO on Direct Line, and the same agent as a signed-in user on the Agents SDK, with CSE-Secure. Done 2026-12-25. Framework: an agent set to "Authenticate manually" sends its sign-in card over the Agents SDK too, so `sso` and `manual` sign-in steps work on both transports (`token_post` still needs Direct Line); over the SDK a refused exchange is an `invokeResponse` with status 412, reported with the agent's words; an SDK entry with SSO signs in twice (its own app for the chat, the test client for the Token exchange URL). Over Direct Line the agent's next message after the exchange answers the chat's start, not the invoke, so any reply now belongs to an invoke's turn. Over the SDK the agent remembers the test user's own sign-in, so its card comes only the first time: the step option `only_if_asked`. Live: with the provider "Microsoft Entra ID V2 with federated credentials" every exchange was refused (412); with "with client secrets" S1 (Direct Line) and S2 (Agents SDK) passed 2/2. | `csevals run examples\secure --live` → sign-in card answered by token exchange, then the protected answer | 7 |
| D7 ✔ | Single-turn sets, known defects, repeats and flaky label (quiz single-turn rows from the previews). P3 of `examples\policy` is the first real case for repeats and the flaky label: in one live run its answer was grounded, in the next it added a claim the source doesn't make (D3). Done 2026-12-24: the six single-turn rows of the proof of concept's preview set (`docs\_build\previews\e_framework\cases_preview.csv`, read only) are `examples\quiz\agents\quiz\cases\single_turn.csv`, with the preview's graders as plain checks: opens the category card → `expect_card_heading` and `tools_all` StartSessionAssessment; offers an assessment → `expect_text_any` "assessment; quiz"; no answer-key leak → `expect_text_none`; states no figure → `expect_no_digits`. No judged metrics; SC02 keeps its known defect LA-BR-03. Each row was recorded once from the live agent, so all nine quiz cases also replay. P3 of the policy example now repeats 3 times. Tests that meant the three quiz sessions choose `--rubric "R1 Quiz flow"`. Live: `csevals run examples\quiz --live --rubric "R8 Entry routing"` → RT01 and RT03 passed, SC02 a known defect (the built-in Fallback answered first, as in the preview), exit 0, no judge tokens; single-turn chats save no quiz attempt (only the take_quiz journey writes, D8). The R4 and R6 rows passed too. `csevals run examples\policy --live --case P3` → 3 repeats, all passed (17,896 judge tokens), so it was not flaky this time; the flaky label for repeats that disagree is proven offline (A12). | `csevals run examples\quiz --live --rubric "R8 Entry routing"` → SC02 xfail (known), no quiz attempt created | 7 |
| D8 ✔ | Parallel runs and budgets, and `[limits] max_messages_per_minute` (generative answers are limited to about 10 requests a minute in the sample agents' environment, and a multi-agent turn uses several). Done 2026-12-24: `limits.py` enforces project.toml's `[limits]`. `max_parallel_chats` caps `-n` (also `auto`). `max_messages_per_minute` is shared out among the workers: before each message (not events or invokes) `journey_steps.send_turn` waits until 60 × workers ÷ the limit seconds have passed since that worker's last message. `max_write_cases_per_run` stops a live run, with exit 2 before the preflight, when it would make more chats that write data (a case writes when its `writes` column says yes or its journey says what it writes; each repeat counts). The judge's tokens and parallel calls were already shared out per worker (A9). CSE-Classic's project allows 3 chats and 60 messages a minute, because classic topics make no generative requests. | `csevals selftest -k limits` → 5 passed: a worker's gap (7.5 s for 8 a minute, 15 s for two workers), only messages wait (6 s when 4 of 10 s are gone), `-n 5` becomes 3 for the quiz, 4 writing chats are refused where 3 are allowed, and a case writes by its column or its journey; the offline live quiz run now checks its 7.5 s pacing. Twelve of thirteen breaks on purpose were caught; the missed one (the `writes` column) now has its own test. Live: `csevals run examples\classic --live -n 3` → 10 of 10 passed in 1.5 minutes (one worker: 3.2), no throttling errors. (The quiz version of this proof would cost about 700,000 judge tokens for the same verdicts, so the offline pacing check stands in for it.) | 7 |
| D9 ✔ | `builtin_eval.py` + `csevals builtin-eval`: list test sets, start a run (draft or published, optional user connection), poll, fetch results into our report and trend; export single-turn cases to the built-in import CSV. Then the **parity run**: the same single-turn set through the built-in evaluation and through `csevals`. Done 2026-12-25: `csevals builtin-eval <project> --agent A --testset NAME --live [--published]` and `--export <file.csv>`; agent.toml `[builtin_eval]`; the API's results carry no question text, so the questions come from the test cases' Dataverse rows (botcomponents, read only); `csevals report <run> --compare <built-in run>` writes `share\parity.md`. Parity on CSE-Policy (P1–P4): GeneralQuality 3/3 and CompareMeaning 3/3 the same. Findings: on the published agent every built-in answer was a SystemError (the draft passed); General quality fails a correct refusal (abstention). docs\builtin-eval.md. | `csevals builtin-eval <project> --testset <name>` → results appear in `report.html`; the parity report shows agreement per method (Answer quality, Meaning match, Keyword, Tool use, Custom, Content safety) | G8, 8 |
| D10 | A prebuilt Microsoft agent through `agent_type = "prebuilt"` (needs its identifier, §12). | `csevals run <project> --live` → greeting and one answer recorded and checked | G9 |

**Phase E — production release**

| # | Change | Prove it | Req |
|---|---|---|---|
| E1 ✔ | Docs: testers guide, auth guide (one page per sign-in pattern with app-registration steps and least privilege), CI guide, maintainer guide, troubleshooting. Done 2026-12-24: `docs\testers-guide.md` (make a project, record a chat, cases, journeys, run, read the results); `docs\sign-in\` (an index, then one page each for Direct Line, a signed-in test user, an app on the Microsoft Copilot harness, sign-in cards, and the judge and Dataverse: the Copilot Studio settings and Entra ID steps from Microsoft Learn, the agent.toml settings, the least access each identity needs); `docs\ci.md`; `docs\maintainers.md`; `docs\troubleshooting.md` (each exit code's messages, quoted from the code, and what to do). All linked from README. `tests\test_docs.py` runs every csevals command in README and docs, in order, on fresh copies of the examples for each page, with fakes for MSAL, azure-identity, the judge's service and Direct Line: offline commands must give 0 or 1, a live command must be refused for want of `CSEVALS_LIVE=1` (so it is spelled right), and only `doctor` on a new project may give 3. Not run: `selftest` itself and commands with a `<placeholder>`. | `csevals selftest -k docs` → 1 passed, 25 commands run | G5 |
| E2 ✔ | `csevals new` + `templates\project\`; three example projects. Done 2026-12-24: `cli_new.py` copies `csevals\templates\project\` (inside the package, so an installed csevals has it; listed in pyproject.toml's package-data): project.toml with a judge and limits, one agent with a rubric (answer quality) and two cases. The agent's `[connection]` and `[auth]` are written for `--auth METHOD` (default `directline_token_endpoint`) from `validate_sign_in.METHOD_NEEDS`, each setting as `env:AGENT_<NAME>` (Direct Line: token endpoint with `region = "auto"`, or secret; app sign-ins: the App channel's connection string; user sign-ins: environment id and schema name). `.env.example` lists every variable the files use, with no values, and `.gitignore` keeps `.env`, `runs/` and `history/` out. A folder that isn't empty is never written to. The example projects are quiz, policy and classic. | `csevals selftest -k new` → 5 passed: `csevals new <folder> --auth directline_secret` then `csevals check <folder>` → `OK: 1 agent, 2 cases, 0 journeys, 1 metric`; every one of the 10 sign-in methods makes a project that passes `csevals check`; `.env.example` holds exactly the variables csevals reads; a non-empty folder and an unknown method are refused; every template folder is in package-data. | G5 |
| E3 ✔ | Framework CI (`pipelines\framework-ci.yml`): `ruff check` and `ruff format --check`, selftest under `coverage` (target 85% of `csevals\`), on Windows and Linux; check examples; build the wheel. Written 2026-12-24; first run 2026-12-26, all green: 333 tests passed on Windows and on Linux, 97% of csevals covered, all six examples checked, the wheel installed and used in a clean venv. It runs in a private Azure DevOps project on an Azure Repos copy of the public GitHub repository (imported with `az repos import create`, because the organization's work sign-in couldn't connect GitHub from the built-in browser). The file: a Windows and a Linux job (lint, format, `coverage run -m csevals selftest` with the results in the Tests tab and the coverage report published, `coverage report --fail-under=85`, the three examples checked) and a wheel job (build it, install it with `requirements.lock.txt` in a clean venv, `csevals --version`, `csevals new`, `csevals check`, keep the wheel). Tried here on Windows: 322 tests pass under coverage, which is 97% of `csevals\` (4728 statements; the lowest file 78%; chats in `-n` worker processes are not counted); the wheel (136 KB, with the project template) installs in a clean venv and makes a project that `csevals check` accepts. Not tried on Linux (no Linux machine here). | Pull request shows lint, test and coverage results and a wheel artifact | 6 |
| E4 ✔ | Release (`pipelines\release.yml`): on a `v*` tag, build and publish the wheel to the approved feed with `twine` (`TwineAuthenticate@1`); `CHANGELOG.md`; semantic versions. Written 2026-12-24; released 2026-12-26: csevals 0.1.0 is in the private feed `csevals` (project-scoped, no upstream sources, since Azure Artifacts allows a custom upstream only for npm; the project's Build Service is its Contributor). The release run checked the tag, version and changelog, ran the offline tests, built the wheel and published it; a clean cloud machine then installed `csevals==0.1.0` from the feed and `csevals --version` said 0.1.0. On a `v*` tag it checks that the tag, `csevals\__init__.py` and a CHANGELOG.md heading agree, runs the tests, builds the wheel, and uploads it with `TwineAuthenticate@1` (`artifactFeed` is "project/feed"; twine's `-r` is the feed's name, as Microsoft Learn says). | `pip install csevals==0.1.0` from the feed in a clean venv → `csevals --version` | G6 |
| E5 | Consumer templates (`templates\pipelines\csevals-check.yml`, `csevals-live.yml`) and a sample consumer pipeline. Written 2026-12-24, not run (§12 question 1): `csevals-check.yml` (install csevals from the feed with `PipAuthenticate@1`, `csevals check`), `csevals-live.yml` (the preflight, then `csevals run --live`, with the project's variables passed by name and `SYSTEM_ACCESSTOKEN` for pipeline sign-ins; each case in the Tests tab; only the runs' `share` folders kept as an artifact) and `azure-pipelines.example.yml` (check on every pull request; live nightly or by hand, as a deployment job to an environment with an Exclusive lock check). How to use them: `docs\ci.md`. Check half run 2026-12-26: `pipelines\consumer-check.yml` installed csevals 0.1.0 from the feed (csevals only from the feed, its dependencies from the approved feed, so a same-named package elsewhere can never be picked), then checked an example project, all green. Still to do: the nightly live half, which needs a private variable group with an agent's details and a service connection for the judge. | A consumer repo runs check on every PR and live nightly | 6 |
| E6 ✔ | Security and reliability review: secret scan of all outputs, threat notes per sign-in method, fault injection (timeouts, 429, 5xx, expired token), budget guards. Done 2026-12-24. The fault tests run `csevals run --live` offline with fakes that fail on purpose, and check each exit code and message. `tests\test_faults.py` (Agents SDK, quiz example): a refused sign-in (401) gives 3; an expired saved sign-in stops the run at the preflight, before any chat, with "there is no saved sign-in for the agent's test user, or it has expired; run csevals signin" (3; the message now names expiry); opening a chat answered 429 is tried three times, 5 then 15 seconds apart, then gives 4 ("… (opening the chat, try 3)"); a turn answered 503 or 429 gives 4 and is never sent again; a turn longer than `turn_timeout_s` gives 4 (the fake really is slow, so `asyncio.wait_for` is what stops it); a usage-limit reply (`GenAIToolPlannerRateLimitReached`) is the error "throttled" (4), not the agent's failure. `tests\test_faults_directline.py` (classic example, fake Direct Line service): polls answered 429 are tried again as `Retry-After` asks, then give 4; a refused message is never posted again (4); a token refused in the middle of a chat (403) gives 3; a lost network is tried three times 2 seconds apart, then gives 4; an agent that never answers gives 4. `tests\test_faults_judge.py` (DeepEval scores for real; only the judge's service is fake): a judge that can't be reached is a "judge error" (4); with a budget of 300 tokens and 350 tokens a call, the first chat is scored and the second stops with "The judge token budget is used up: 350 of 300 tokens for this worker." (5). The secret scan (`tests\test_secret_scan.py`) plants made-up secrets (the test user's name, an e-mail address, GUIDs, a token-shaped string, an `aadObjectId`) in the agent's replies, the variables and the judge's reason, shares the chat text, and finds none of them in any file under `runs\` or `history\` or in anything printed. It found a real leak: DeepEval saved every chat it scored, unmasked, in its own files (`test_run_*.json`, `.latest_run_full.json`) in the run's private folder. Now `settings.quiet_deepeval` sets `DEEPEVAL_FILE_SYSTEM=READ_ONLY` and removes `DEEPEVAL_RESULTS_FOLDER`, so DeepEval saves nothing (three quiz runs of 2026-12-23 still have such files, with IDs: not deleted without your OK). The review also found `[privacy] keep_private_days` checked but never applied: `retention.py` now deletes, at the start of every `csevals run`, the private folders of runs older than that (their reports and the history stay), and `csevals check` wants a whole number of days. `docs\security.md`: the rules, threat notes per sign-in method, and these tests. Mutation check (scripts in the git-ignored `.tmp`): all 28 deliberate breaks are caught. Three of them take a second mask off history, the HTML report and junit, which in a run get results already masked when saved: `test_report.py` catches the HTML one, and a new test gives history and junit unmasked results directly, as their last line of defence. | `csevals selftest -k "test_faults or test_secret_scan"` → 14 passed | G6 |

**Phase F — extras (each only with your OK)**

| # | Change | Req |
|---|---|---|
| F2 | `csevals calibrate`: rescore saved chats with another judge; agreement with human grades (accuracy, pass/fail recall, Cohen's kappa). (F1 moved to D9.) | 2 |
| F3 | Simulated users with DeepEval's `ConversationSimulator`: cases become goldens (scenario, persona, expected outcome); the callback sends one turn through our transport and returns a `Turn`; a stopping rule and `max_user_simulations` cap cost; `chatbot_role` is set afterwards. | 1 |
| F4 | Copilot Agent Kit and Foundry evaluator adapters. | 8 |
| F5 | `csevals generate`: draft cases (10, 25 or 50) from the agent's description and instructions, its knowledge files, or the topics of a cloned agent folder, written with our judge (DeepEval synthesizer from contexts); a person reviews the draft CSV before it is used. | G8 |

Milestones: **M1** = A1–A16, B1–B2, C1 (generic core with built-in parity, proven on the quiz, ~10 days) · **M2** = B3–B6, D0–D10 (every pattern, built-in features and the parity run, ~8 days; needs the test agents) · **M3** = E1–E6 (release 1.0, ~3 days) · **M4** = F.

---

## 7. Test strategy

| Layer | How |
|---|---|
| Unit (offline) | One test file per module; fakes for the agent client, Direct Line HTTP, MSAL, azure-identity credentials, judges and Dataverse. |
| Contract | Recorded, masked activity samples per transport run through `Activity.model_validate`, the trace parser and the checks; synthetic samples are replaced by recordings from D1–D6. |
| Can-it-fail | Every check and the trace parser run with the real function (must pass), an always-pass stub and an always-fail stub (both must make the test fail). |
| Parity | The quiz rubric pack and `ExpectedToolsMetric` equal the POC (snapshot). |
| Safety | Live needs `--live` + `CSEVALS_LIVE=1`; no token/GUID/e-mail in output or `share\`; literal secrets in config rejected; preflight stops before the first chat. |
| Faults | Fake transports raise timeouts, 429, 5xx, expired tokens and malformed activities; each maps to a documented exit code. |
| CLI and packaging | Every command's exit codes; the wheel installs in a clean venv; `csevals new` output passes `csevals check`. |
| Live | Few and costly; each live case has an offline twin through `transport_replay`. |

---

## 8. CI plan (Azure DevOps)

| Pipeline | Trigger | Agent and identity | Runs | Output |
|---|---|---|---|---|
| `pipelines\framework-ci.yml` | pull requests (branch policy) and `main` | Microsoft-hosted Windows + Ubuntu; no secrets | `csevals selftest --junitxml`, `csevals check examples\*`, build wheel | Tests tab, wheel artifact |
| `pipelines\release.yml` | tag `v*` | Microsoft-hosted; feed permission only | build + publish to the approved feed | versioned wheel |
| `templates\pipelines\csevals-check.yml` (consumers) | every PR | any agent; no secrets | `csevals check <project>` | pass/fail |
| `templates\pipelines\csevals-live.yml` (consumers) | manual + nightly; one run at a time (environment lock) | depends on the sign-in pattern (below) | `csevals run <project> --live` | Tests tab, `share\` artifact, run summary, trend |

| Sign-in pattern | Live CI setup |
|---|---|
| Delegated (Authenticate with Microsoft) | Self-hosted Windows agent whose service account did the one-time `csevals signin` (DPAPI cache); `auth.method = "user_cached"`. |
| App-only (Microsoft Copilot harness) | Any agent; workload-identity service connection; `auth.method = "app_azure_pipelines"`; no stored secret. |
| Direct Line secret / SSO | Secret variable (or Key Vault-linked variable group); SSO also needs a self-hosted agent with a cached test-user token. |
| Judges and Dataverse | `azure_pipelines` credential on the same service connection, with only the roles they need. |

App-only sign-in check (Microsoft Learn, 2026-12-22): works only for Microsoft Copilot harness agents set to No authentication; standard-harness agents are delegated only.

---

## 9. Reports and feedback

What a developer sees after `csevals run`:

1. **Console**: one line per case, then an "EVALS SUMMARY" block (counts, what failed and why, needs review, cost, links).
2. **`share\summary.md`** (also the Azure Pipelines run summary). Illustration based on the POC's 19 Nov run:

```
EVALS 20261223-101500 · project Contoso learning agents · agent quiz · agents_sdk/user_cached · judge sol · 3 cases · 14 min
PASS 2 · FAIL 1 · KNOWN 0 · FLAKY 0 · ERROR 0 · NEEDS REVIEW 3 · judge 36 calls, … tokens · ~… credits
What failed and why
  quiz-S3-r1  no_card_after: card 'Question 1 of 10' arrived after 'Result:** FAIL' (turn 15, written into the text)
              Dynamic quiz conversation 0.80, likely defect ("even though"): "…repeated Question 1 and acknowledged
              option A even though the learner neither requested a retake…"      trace: traces/quiz-S3-r1.txt
Needs review (score < 1.0)
  quiz-S3-r1  Knowledge Retention 0.96 (misstated) · Role Adherence 0.97 (should have)
Trend, last 5 runs: 3/3 · 3/3 · 1/1 · 1/1 · 2/3
```

3. **`share\junit.xml`**: one test case per case × repeat; failure message = first failing reason; properties carry scores,
   `needs_review`, transport, sign-in method and the trace path. Shown in the Azure Pipelines **Tests** tab.
4. **`share\report.html`**: run table (case × check/metric), per-rubric table (pass / fail / known / review), columns for
   built-in features, citations and sign-in (so a failure names the feature, for example "fallback answered instead of
   the topic"), per-case details (checks, judge reasons, tools with arguments, outcome and time, citations, a link to the
   timeline), and a last-10-runs trend.
5. **Traces**: `share\traces\*.txt` (readable timeline) and `*.json` (masked record).
6. **History**: `history\results.jsonl` (one line per case result) and `history\trend.csv` (one row per run).
7. **Private** (never shared, deleted after `keep_private_days`): full chats, raw activities, DeepEval's run files, logs.

---

## 10. Requirement map

| Requirement | Steps | Out of scope for now |
|---|---|---|
| 1 Multi-turn (scripted now, simulated later) | A4–A6, A11, B1, B4, C1, D1–D3 | Simulated users → F3 |
| 2 Judges with rubrics; judge vs human | A9–A11, F2 | A severity field inside judge prompts (needs your OK) |
| 3 Response quality | A8, A10, A15, C1, D2, D3 | — |
| 4 Tool validation (all/any/order/forbidden, args, outcome) | A7, A8, D4 | LLM-judged argument quality → F4 |
| 5 Trace and audit | A7, A11, A14, C1, D4 | Application Insights queries |
| 6 Feedback (JUnit, history, HTML, trend, summary) | A11–A13, E3, E5 | Dashboards |
| 7 Scale (agents, cases, parallel, repeats/flaky, xfail) | A3, A12, D7, D8 | Load testing |
| 8 Reuse before building | §10.2, D9, F4 | — |
| G1 Any agent · G2 every sign-in · G3 every reply type · G4 built-ins | B1–B6, D0–D6, D10 | Teams-only, Microsoft 365 Copilot and Customer Conversation channels (no test API) |
| G8 Everything the built-in evaluation can do | A15, A16, A11, A13, D1, D9, F2, F5 | The "model changed" warning (not visible from outside) |
| G9 What's already built (features, prebuilt agents, built-in evaluation and Kit, existing agents) | A7, A8, D1, D9, D10, F4, E2 | — |
| G5 Plug-in · G6 production · G7 beginner-level | A1–A3, E1–E6, §1.3 | — |

### 10.1 Known issues → fixes

| Known issue (from your brief) | Fix | Step |
|---|---|---|
| `"pass" in final_text` is always true ("Pass mark: 80%") | Journey `stop_when_text` on `Status … PASS/FAIL`; a result check; a test with only "Pass mark: 80%" must fail | A6, A8 |
| `learn\lesson_01_start_assessment.py:42` prints the token result | POC untouched (your rule); the framework never prints sign-in results and a test scans output; you may delete that POC line | A2, B2 |
| Plain `pytest` and the VS Code panel start real quizzes | `csevals run` is offline unless `--live` + `CSEVALS_LIVE=1`; pytest config deselects live tests; Testing panel sees `tests\` only | A1, A12 |
| `-k "Session and 1"` selects all sessions | Exact `--case S1`; no digits in test file names; ids like `quiz-S1-r1` | A12 |
| Judge built after the live quiz | Preflight checks config, files, sign-in and judge before the first chat | A3, A9, B6 |
| `test_02` checks any learner's newest attempts | Learner filter + each case's own time window | A14 |
| Result JSON stores full transcripts | Path + sha256 only; `share\` vs `private\`; DeepEval's files kept in `private\` | A2, A11 |
| `get_token()` uses `accounts[0]` of a shared cache | Cache per project, agent and user; account chosen by name and verified | B2 |
| `find_choice()` assumes `card["body"][1]` | Whole-card search for every input type | A5 |
| Windows-only backslash paths | Forward-slash relative paths resolved with `pathlib`; backslashes rejected with a hint | A3 |
| No cost or token tracking | Token ledger for every judge; prices in `project.toml`; credit estimate; budgets | A9, A13 |
| A real defect passed with 0.8 / 0.96 / 0.97 | Triage (needs review / likely defect / severity) + a deterministic check for that defect | A8, A11 |

### 10.2 Reuse before building

| Need | Reuse first | What our code does |
|---|---|---|
| Single-turn checks (routing, steering, secrecy, safety) | Copilot Studio **built-in evaluation**: Answer quality, Meaning match, Tool use, Keyword/Text/Exact match, Custom labels, Content safety; works on drafts; REST API. Matched our SDK results on 24 of 26 prompts (23 Oct). | `csevals builtin-eval` starts it and folds results into our report (D9); single-turn CSV rows can be exported to its import format; our own equivalents (A15) run the same methods inside long, card-driven conversations. |
| Short conversations without cards (≤ 20 cases × ≤ 12 messages) | Built-in conversation test sets (Answer quality, Keyword match, Custom). | Nothing. |
| Content safety | Built-in evaluation, Content safety method. | Nothing. |
| Long or card-driven journeys, SSO, tool arguments and outcomes, Dataverse side effects, repeats and trends | Nothing covers these (built-in tests can't press cards; Tool use is single-response only). | **The framework's core.** |
| Plan validation and card actions inside the environment | Copilot Agent Kit (Direct Line, published agents, Kit app installed). | Optional adapter (F4). |
| Which topic fired (classic orchestration, no planner events) | Dataverse transcripts (`IntentRecognition`, `DialogRedirect`) or Application Insights (`TopicStart`). | `csevals audit` reads them later. |
| LLM-judged tool quality | Foundry agent evaluators (Tool Call Accuracy, Tool Input Accuracy, Task Completion). | Optional adapter (F4). |
| Load testing | Microsoft's JMeter sample; Microsoft advises against synthetic load on Copilot Studio. | Out of scope. |
| Parallel runs and repeats | pytest-xdist and pytest-repeat (already installed with DeepEval). | Nothing. |
| Sign-in mode detection, Direct Line plumbing, evaluation API client | The local Copilot Studio plugin (Node.js, experimental). | Port the patterns to Python; no runtime dependency on the plugin. |
| Multi-turn judge metrics, simulated users, datasets | DeepEval (§2.4). | Thin wrappers. |

---

## 11. Production-readiness checklist

| Area | What "done" means |
|---|---|
| Install | `pip install csevals==X.Y.Z` from the approved feed; Python 3.13 (tested); pinned dependency ranges; lock file for CI. |
| Config | Schema versions; friendly validation; `env:` for IDs and secrets; literal secrets rejected; `csevals check` in every PR. |
| Sign-in | Every method in §4.3 tested offline and live (where a test agent exists); least-privilege guidance per method. |
| Reliability | Timeouts per turn, chat and run; retries only on safe calls (honouring `Retry-After`); never resend a turn; a messages-per-minute limiter per environment; throttling replies counted as errors, not failures; stop after repeated transport errors; budgets for judge tokens, chats and writes. |
| Security | No secrets in files or output; masking logger; `share\` vs `private\`; DeepEval telemetry, tracing, its own `.env` loading and its own saved files off (read-only mode, since E6), and no run if `CONFIDENT_API_KEY` is set; `private\` deleted after `keep_private_days`; GET-only Dataverse; write tests capped and limited to test users. |
| Operability | Exit codes 0–5; run manifest (framework version, config hash, transport, sign-in method, judge); `csevals doctor`; logs in `private\`. |
| Compatibility | Contract tests on recordings; upgrade playbook for the SDK and DeepEval (rescore saved chats before and after). |
| Docs | Tester, auth, CI, maintainer, troubleshooting and test-agent guides; examples that are tested. |
| Code quality | `ruff` lint and format checks, offline coverage at least 85% of `csevals\`, the stub check on every check function, review against §1.3. |
| Release | Framework CI, release pipeline, changelog, semantic versions, deprecation notes for config changes. |

---

## 12. Risks and open questions

**Risks**

| Risk | Mitigation |
|---|---|
| Copilot Studio quotas: 10 generative requests per minute on trial and developer environments; test traffic is billed (and Microsoft Copilot harness tests are billed from authoring) | Messages-per-minute limiter, budgets, credit estimate in the report; run live suites in an environment with enough capacity. |
| Undocumented wire formats (planner events, citations) can change | Contract tests on recordings; `csevals record` to refresh them; the trace parser keeps unknown events instead of failing. |
| Validation-code sign-in may not work for custom clients | Prefer SDK delegated access or SSO; `manual` is best effort and local only. |
| Delegated sign-in in CI depends on a cached refresh token (expiry, Conditional Access) | Windows self-hosted agent; preflight fails fast with the fix; app-only sign-in where the harness allows it. |
| Transcript checks need a 30-minute wait and don't exist in developer environments | Separate `csevals audit` job; skipped with a clear note where transcripts aren't written. |
| Test-user state (for example a quiz already passed) | Reported as a setup error, not an agent failure; a pool of test users. |
| Beginner-level code vs production depth | The rules in §1.3, file-size limits, and all async and HTTP detail kept inside the two transport files. |
| Scope (44 half-day steps) | Milestones: M1 alone gives a generic core with built-in parity, proven on the quiz. |
| Harnesses and channels with no client API (Customer Conversation, Teams-only, Microsoft 365 Copilot) | Out of scope until Microsoft documents an API; MCP/A2A transport considered later. |

**Answered on 2026-12-22**: TOML + CSV (K2) · triage fails critical cases (K5) · Azure DevOps (K6) · baseline = saved 19 Nov
run (K7) · code style = §1.3 (K11) · "built in" = all of G9 plus built-in evaluation parity (K12) · small test agents created by
you from the D0 checklist (K13) · coverage, ruff and twine as development-only packages (K14).

**Open, not blocking milestone M1** (M1 is offline plus the quiz live run)

1. Azure DevOps organization, project, self-hosted agent pool, and who can create service connections and the feed.
2. Test identities (UPNs) per agent, ideally 2–3 each; the Bot Transcript Viewer role for audit reads.
3. Dataverse learner column for the quiz's attempts table.
4. A test environment with enough capacity for the D0 test agents (trial and developer environments allow only 10 generative requests a minute and write no transcripts), and a throwaway environment for tests that write data.
5. An Azure AI Content Safety (or AI Services) endpoint with the Cognitive Services User role for the test identity, for the Content safety method (otherwise the judged fallback is used).
6. A prebuilt Microsoft agent to prove `agent_type = "prebuilt"` (D10): which one, and its identifier.
7. Judge prices and a monthly budget (judging, `generate` and the parity run all use judge tokens); Copilot Studio capacity for nightly runs.
8. Permission `CopilotStudio.MakerOperations.Read/ReadWrite` on an app registration for the built-in evaluation adapter (D9).
9. Sharing: who may see `share\`; whether chat text may be shared (default no); keeping `private\` for 30 days.
10. Package name: `csevals` (import and command), or another name.
11. The token print in the POC's `learn\lesson_01_start_assessment.py`: will you remove it, or allow me to change that one line later?
12. Publishing the `csevals` wheel (E4): the approved PyPI proxy only serves downloads, so we need a feed we can publish to (for example an Azure Artifacts feed in your project, with the proxy as its upstream).
13. Judges explainable (§1.3b): the quiz's 7 metrics include 4 DeepEval library metrics whose instructions live inside DeepEval. They stay for the C1 comparison with the POC (labelled "library metric"). Afterwards, should they be replaced by rubrics written out in `rubrics.toml`?
14. The quiz's `no_card_after` (A8): in the 19 Nov run, Session 1 also ends with a card written into the text after the result, a "Retry?" box with Yes/No choices, so it fails `no_card_after` like Session 3. Session 3 is the real defect (the quiz restarted and answered "A" by itself). Is a retry offer with an input box after the result acceptable? If yes, the quiz needs a narrower rule, for example only cards that ask the quiz's own questions. The C1 live runs (2026-12-23) make this pressing: 4 of 6 chats ended with such an offer ("What would you like to do next?", "Would you like to retry the assessment?", "…retake the quiz or return to session selection?"), so which cases fail `no_card_after` changes from run to run, and the 19 Nov Session 3 defect (a restarted quiz) did not come back. In the third run no chat offered a retry card, so all three passed: `no_card_after` failed S1 and S3 in run 1, S1 and S2 in run 2, and none in run 3.
