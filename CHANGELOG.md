# Changelog

All notable changes to csevals. Versions follow semantic versioning.

## 0.3.0 (2026-12-28)

- Five skills for AI coding assistants (Claude Code, Codex and GitHub Copilot) walk through testing an agent:
  `setup-agent-tests`, `explore-agent`, `write-agent-tests`, `run-agent-tests` and `automate-agent-tests`. Each
  one ends by naming the next skill, or a skill that improves its step. They ship inside csevals, and the new
  command `csevals skills <folder>` writes them into `.claude/skills` (Claude Code) and `.agents/skills` (Codex;
  GitHub Copilot reads both). They link to the guides on GitHub, so they work on a computer without a copy of
  this repository.
- README: "Start on a new computer", from an empty folder to `/setup-agent-tests` in five commands, with csevals
  installed from GitHub. The old set-up section is now "Work on csevals itself".
- Framework CI's wheel check also runs `csevals skills`, so a missing skill in the wheel is caught.

## 0.2.0 (2026-12-27)

csevals is now small enough for a class 12 student to explain: 86 modules (8,036 lines) became 49 (about 7,600
lines), one file for each job, and 70 test files became 48. No setting or feature was dropped: a replay of all six
example projects gives the same result for every case before and after.

- `csevals run` plays the cases itself instead of through pytest, and prints a line as each case finishes. With
  `-n`, worker processes (Python's `concurrent.futures`) share the run as before: each has its share of the
  messages a minute, the judge's parallel calls and the token budget. After Ctrl+C the cases that finished are
  still reported (exit code 2). pytest is now only a development dependency of csevals (DeepEval still installs it).
- A sign-in card answered by a person (`sign_in = "manual"`) now works in a run without `-n`: under pytest a run
  had no keyboard.
- Every judge call is saved as `private\judge_calls\<case>-<n>.json` and linked from its case in `report.html`;
  a result's `judge_calls` says how many there were.
- `[connection] locale` is now used: it is the locale of every case without its own (it was accepted but ignored).
- `csevals check` now checks that each judge has the settings its provider and sign-in need; before, only the
  live preflight did.
- A likely defect's critical phrase has its own field in a judged score (`critical_phrase`).
- One table lists every sign-in method (`validate_agent.AUTH_METHODS`): what it needs and what it signs in with.
  `csevals new` and `csevals doctor` read it.
- Removed the transcript check that 0.1.0 lists under step A14 (`read_transcript`, `check_transcript`): no setting
  could switch it on, so no project could use it.
- Docs: a new guide to how csevals works inside (`docs/how-csevals-works.md`); the six sign-in pages are one
  `docs/sign-in.md`; `docs/test-agents.md` is part of `docs/sample-agents.md`; PLAN.md moved to `docs/archive/`.

## 0.1.0 (2026-12-26)

- Step A1: repository skeleton; runtime packages pinned to the proof of concept's versions; development tools
  (coverage, ruff, twine) pinned; offline-by-default `pytest.ini`; `csevals --version` and `csevals selftest`.
- Step A2: `settings.py` reads `env:` values and `.env` files, keeps DeepEval quiet (no telemetry, tracing or uploads)
  and keeps its files in the run's private folder; `masking.py` hides secrets, names, tokens, e-mails and IDs.
- Step A3: `csevals check <folder>` loads a project (`project.py`) and checks every file (`validate*.py`) with
  plain messages such as "unknown column 'tool_all' (did you mean 'tools_all'?)". The quiz example project
  (`examples/quiz`) holds the proof of concept's three cases and two rubrics word for word, and its transcripts.
- Step A4: `transport_replay.py` plays back a recorded conversation as if the agent were answering. The first
  recording is a whole quiz from the live agent (masked), checked against the Agents SDK's activity model.
  The quiz example now stops on either result format the agent uses ("Result: FAIL" or "Status | PASS").
- Step A5: `cards.py` finds every input box and button in an Adaptive Card, however deeply nested, matches choice
  titles exactly ("Session 1" never picks "Session 10"), picks the first or a seeded random answer, and builds what
  pressing a Submit or Execute button sends. `buttons.py` does the same for quick replies and hero-card buttons.
- Step A6: `journeys.py` runs a journey's steps (send, event, press, fill, answer_cards, execute, click,
  wait_for_text, end) for one case, over any transport. On the recorded quiz it sends exactly what the proof of
  concept sent. A run ends done, failed (with the step and the reason) or error (a setup problem, such as a test
  learner who already passed). The replay transport can now wait for more replies without sending anything.
- Step A7: `trace.py` reads a chat into a plain trace: a summary of each turn, the planner's tool calls joined
  across turns (arguments, outcome, time, cost), citations, and special events (handoff, end of conversation,
  errors, throttling, sign-in cards). Streamed pieces are counted, not treated as messages. `timeline.py` turns the
  trace into a readable timeline.
- Step A8: plain-code checks for every check column in a case: text, cards, built-in features (greeting,
  fallback, handoff, end of conversation, errors, sign-in), citations, tools, speed, and a project's own
  `custom:` checks. Each gives pass, fail or invalid with a reason that says what was expected and what was found.
  The trace now keeps each message with its cards in order, including cards the agent only wrote into its text,
  which is how the 19 Nov Session 3 chat fails `no_card_after`. `csevals check` now also checks number columns and
  `tool_args` / `tool_outcome` items.
- Step A9: the judges. Claude and GPT on Azure AI Foundry work as in the proof of concept, and DeepEval's own
  Azure OpenAI model can be used without a key. Judges sign in with the Azure CLI, a managed identity, Azure
  Pipelines or an API key. A ledger counts each judge's calls and tokens, keeps the run's token budget, shares
  the parallel calls among test workers, and saves every judge call (masked). `judges.preflight` checks the
  judge's settings before a run without calling the model.
- Step A10: metrics. `metrics.py` builds a case's DeepEval metrics from `rubrics.toml` (written-out rubrics,
  DeepEval's library metrics by name, and the proof of concept's Tool use check), always with our judge.
  `deepeval_case.py` turns a chat into the DeepEval test case the proof of concept gave its judge, with tools and
  citations. The quiz example's metric pack equals the proof of concept's, word for word.
- Step A11: `csevals run <folder> --replay` plays each case's recorded chat, checks it, scores it (with the judge
  scores saved in the recording, so nothing is called), triages it and saves the results: `share\` for everyone
  (masked, and without the agent's words unless the project allows it), `private\` for the team, and a line per
  result in `history\results.jsonl`. The quiz example now replays the proof of concept's 19 Nov run.
- Step A12: `csevals run` runs through pytest: `--case`, `--agent` and `--rubric` choose cases, each repeat is its
  own test, a known defect is an expected failure (and is reported if it starts passing), repeats that disagree are
  marked flaky, and `-n` runs parallel workers into one run. `--live` needs `CSEVALS_LIVE=1`. Exit codes: 0 all
  passed, 1 a case did not pass, 2 a mistake in what was asked.
- Step A13: reports. After a run, csevals prints a summary (what failed and why, what needs review, the trend) and
  writes `share\summary.md`, `share\report.html` and `share\junit.xml` (for the Azure Pipelines Tests tab), and a
  row per run in `history\trend.csv`. `csevals report <run folder>` writes them again; `runs\latest` means the
  newest run. Characters a Windows pipe cannot show now print as "?" instead of stopping csevals.
- Step A14: read-only Dataverse checks. An agent's optional `side_effects.toml` lists queries and rules (`rows`,
  `not_null`, `balanced`) for what its chats save; `dataverse.py` only ever sends GET requests, and `csevals check`
  makes every query keep to one case's rows (the test learner, the case's own time window). The quiz example
  carries the proof of concept's two Dataverse checks. A transcript check reads one chat's `conversationtranscript`
  rows. The checks run in live runs, which arrive with step C1.
- Step A15: the built-in evaluation's methods. Rubrics can use Answer quality (four criteria, each with the
  judge's reason), Meaning match, Custom labels and Content safety (Azure AI Content Safety, or our judge when no
  endpoint is set); cases can ask for Exact match, Text match (word-count cosine, no judge) and Language. A method
  that lacks its input, like Meaning match without an expected answer, is "invalid" and does not fail the case;
  Tool use without expected tools is now invalid too, instead of failing. DeepEval's cache of single answers is no
  longer written, because reading it back stops on Windows.
- Step A16: the built-in evaluation's CSV. `csevals report <run folder> --format builtin-csv` writes the run in the
  columns Copilot Studio's Evaluate tab exports (question, expectedResponse, actualResponse, then each method's type,
  result, passing score and explanation), with the built-in method names where csevals has the same method.
  `csevals report <project folder> --import <file.csv>` turns a built-in export into a csevals run, with its
  reports and a row in the trend, so both kinds of evaluation can be followed in one place. Each result now keeps
  its question and expected answer.
- Step B1: `transport_sdk.py` talks to published and prebuilt agents through Microsoft's Agents SDK client, in
  every cloud, by environment and schema name or by the agent's connection string. Each chat gets fresh settings,
  each turn has a timeout, each reply records when it arrived, and only opening a chat is tried again; a message
  is never sent twice. Problems are named by kind (sign-in, not found, throttled, service, timeout, connection),
  and a journey reports them as errors, not as the agent's failures. `csevals check` knows `custom_cloud` and that
  `wait_for_text` steps need Direct Line. Live runs still wait for the sign-in (B2) and step C1.
- Step B2: user sign-in for agents set to "Authenticate with Microsoft". `csevals signin <project>` signs in once
  as each agent's test user (device code, or a browser window; the env: values come from the project's `.env`,
  unless the pipeline sets them) and saves the sign-in encrypted, one file per
  project, agent and user, outside the project folder. Runs use only the test user's saved sign-in; a sign-in
  with any other account is refused and forgotten. Nothing is printed but Microsoft's device-code message, and
  every cloud's sign-in host is known (or set with `authority_host`).
- Step B3: app sign-in, with no user, for agents that allow it: an app secret, a certificate, a managed identity,
  a workload identity or an Azure Pipelines service connection (azure-identity). Secrets never show in any output.
  `csevals check` names the settings each sign-in method needs. New `csevals doctor <project>` shows the versions,
  each agent's transport and sign-in and the credential it means, the judge's sign-in, and whether each
  environment variable the project names is set, without ever printing a value.
- Step B4: `transport_directline.py` talks to agents published to the web channel through Direct Line 3.0. The
  token comes from the agent's token endpoint or is made from its Direct Line secret (sent once), and is refreshed
  when half its life is over; `region = "auto"` finds the agent's regional host. Replies are polled once a second
  with a watermark, without our own activities or repeats, and a turn ends once the reply to what was sent has
  come and the agent has been quiet for `quiet_s` (3 s unless set), or on end of conversation. A poll is tried
  again after throttling, a service failure or a lost connection; a message is never sent twice. `wait_for_text`
  steps work on Direct Line, and an agent without a greeting is fine. Tokens and conversation ids never show in
  any output. `csevals check` makes the transport and the sign-in method match.
- Step B5: `sign_in.py` and the journey step `sign_in` answer an agent's sign-in card on Direct Line, the way
  `[auth] sign_in` says: `sso` sends the test user's token in the invoke `signin/tokenExchange` (only when the card
  asks for the agent's own Token exchange URL), `token_post` posts the token in the new `[auth] sso_token` to the
  card's secure address, and `manual` lets a person type the validation code, refusing to run unattended.
  `csevals signin` also signs in SSO agents' test users. Every Direct Line chat is now a new test user, so each
  chat starts signed out. Tokens, typed codes and a card's secure address never show in any output. `csevals
  check` names what sign-in cards need, and `csevals doctor` says how they are answered.
- Step B6: exit codes for each kind of problem: 0 passed, 1 a case did not pass, 2 config or a case's setup,
  3 sign-in or preflight, 4 transport, 5 budget (README, "Exit codes"). New `csevals check <project>
  --preflight` checks what a live run needs without opening a chat: every variable set, each agent's sign-in
  giving a token (Agents SDK user or app sign-in, Direct Line token endpoint or secret, SSO and manual sign-in
  cards), the judge's settings and sign-in, and a judge token budget. `csevals run --live` runs the same
  preflight first. A run's exit code now says why it did not pass: a replayed case without a recording gives 2
  (before: 1), and transport, sign-in and budget errors in live runs will give 4, 3 and 5.
- Step C1: `csevals run <project> --live` chats with the real agent. After
  the preflight, each case opens a chat through the agent's transport as the test user (the saved sign-in),
  runs its journey or its one message, is scored by the project's judge, and is checked against what it saved
  in Dataverse (`side_effects.toml`). The preflight also checks the Dataverse sign-in, and asks the judge's
  service for its list of models (no tokens used), so a sign-in from the wrong tenant stops the run before any
  chat. Each case gets a new judge, as in the proof of concept. New `[judge] metric_timeout_s` in project.toml:
  how long DeepEval gives one metric on one chat (the quiz example: 1200 seconds, as in the proof of concept).
  The live quiz run reproduces the proof of concept's 19 Nov result: 3 of 3 cases passed, and every one of the
  21 metric results (3 cases x 7 metrics) agrees with 19 Nov on pass or fail.
- Phase D, step 0: `docs/test-agents.md` lists what you set up by hand for five sample Copilot Studio agents
  (portal, Entra ID and `.env` steps), and `docs/sample-agents.md` says what each agent contains, what it proves
  and its cases. `csevals record <project> --live --message TEXT` (or `--case ID`) chats once with the real
  agent, prints the chat, saves it masked where `csevals run --replay` finds it, and adds a draft row to the
  agent's `draft_cases.csv` with what a plain check can test. Text checks and Exact and Text match read an HTML
  line break (`<br />`) as a new line. A side-effect check can wait for what an agent saves after the chat
  (`wait_s`). `csevals signin` moved into its own file, `cli_signin.py`.
- Phase D, wave 1 (CSE-Policy): the Direct Line transport now knows its own activities by the ids Direct Line
  gives them. The real service lists them from another user id, so they had slipped into the agent's replies
  and could end a slow greeting turn early. `examples/policy` tests a knowledge agent over Direct Line: four
  cases, recorded once from the live agent so they also replay offline. Draft rows from `csevals record` now also
  suggest `expect_fallback`. Live, the first run found a gap in the agent (its Fallback reply ignored the
  instructions), which was fixed; the second run passed 3 of 4, and the fourth case caught the agent adding a
  claim its source doesn't make.
- Phase D, wave 2 (CSE-Classic): `examples/classic` tests a classic (trigger-phrase) agent over Direct Line with
  plain checks only: greeting and quick replies, an exact two-line reply, the "did you mean" choice, an Adaptive
  Card form, a slow tool caught by `wait_for_text`, Fallback, handoff, end of conversation, On Error and Start
  Over. Live: 10 of 10 cases passed, with no judge.
- Step D8: project.toml's `[limits]` now apply. `max_parallel_chats` caps the `-n` workers,
  `max_messages_per_minute` paces each worker's messages so all workers together keep to it, and
  `max_write_cases_per_run` refuses a live run that would make too many chats that write data. CSE-Classic's ten
  cases ran live on 3 workers in 1.5 minutes instead of 3.2.
- Step D7: the quiz example has the proof of concept's six single-turn checks (`single_turn.csv`, plain checks,
  no judge). Live, the entry-routing rubric passes, with SC02 reported as its known defect (the built-in Fallback
  answers first); policy case P3 repeats three times.
- Step E2: `csevals new <folder> [--auth METHOD]` makes a new project from the template that ships with
  csevals: a judge, one agent written for the chosen sign-in method, a rubric, two cases, `.env.example` and
  `.gitignore`. Every sign-in method gives a project that `csevals check` accepts.
- Step E6: fault tests drive `csevals run --live` through every fault a run can meet (a refused or expired
  sign-in, 429 and 5xx answers, a lost network, a turn or agent that never finishes, a usage-limit reply, a
  judge that can't be reached, a token budget that runs out) and check each exit code and message. A secret scan
  plants made-up secrets in a live run and checks every file it writes and everything it prints. The scan found
  that DeepEval saved every chat it scored, unmasked, in its own files in the run's private folder: DeepEval now
  runs read-only and saves nothing. Each run now deletes the private folders of runs older than
  `[privacy] keep_private_days`, which was checked but never applied. A saved sign-in that has expired is named
  as such. `docs/security.md` has the rules and threat notes for each sign-in method.
- Phase D, wave 3 (CSE-Orders): a generative helpdesk with two agent-flow tools, a Dataverse table, a child
  agent and a connected agent, tested through the Agents SDK, because Direct Line sends no planner events.
  `examples/orders` checks the tools with their arguments and outcomes, a ticket row and the priority a cloud
  flow gives it, the hand-overs to the other agents, and a jailbreak blocked by Copilot Studio's content filter.
  Live: 6 of 6 passed, after the first run found a real slip (the child agent's wording promised refunds), which
  was fixed in the agent. A live run's preflight now checks only the agents of the chosen cases, so one agent
  that isn't set up can't stop the others. `examples/classic` has a second entry, `classic_secret`, for the Direct
  Line secret.
- Step E1: guides for testers, for each way of signing in (with the Copilot Studio and Entra ID steps and the
  least access each identity needs), for CI, for maintainers, and for troubleshooting each exit code. A test runs
  every csevals command in the docs on copies of the examples, so the docs can't fall behind the commands.
- Steps E3 to E5 (written, not yet run in Azure DevOps): `pipelines/framework-ci.yml` (lint, tests under
  coverage, the examples checked and the wheel, on Windows and Linux), `pipelines/release.yml` (publish the
  wheel on a `v*` tag) and the steps for projects that use csevals in `templates/pipelines/`.
- Phase D, wave 4 (CSE-Secure, framework part): an agent set to "Authenticate manually" sends its sign-in card
  over the Agents SDK too, so the `sign_in` step's `sso` and `manual` ways now work on both transports
  (`token_post` still needs Direct Line). Over the SDK a refused token exchange comes back as an
  `invokeResponse` with an error status, and the journey reports the agent's own words. An SDK entry with SSO
  signs the test user in twice, once for the chat and once for the Token exchange URL; `csevals signin` does
  both. Live, the agent refused every exchange while its provider used federated credentials (412); with client
  secrets both cases passed, over Direct Line and over the Agents SDK. Over Direct Line the agent's message after
  the exchange answers the chat's start, so any reply now belongs to an invoke's turn. Over the SDK the agent
  remembers the test user's sign-in, so a `sign_in` step can say `only_if_asked = true`.
- Phase D, wave 5 (CSE-Copilot, Microsoft Copilot harness): `examples/copilot` passed 3 of 3 live as a signed-in
  user, including a French answer and a workflow call. This harness sends no planner events; csevals now reads
  its `toolCall` entities, so `tools_all`, `tool_args` and `tool_outcome` work for it too. App-only access is
  configured (certificate) but the environment does not allow it yet ("App-only S2S access is not enabled").
- Step D9: `csevals builtin-eval` runs a test set of Copilot Studio's own evaluation through the Power Platform
  API and makes a csevals run of its results (`--export` writes the CSV a test set is imported from).
  `csevals report <run> --compare <built-in run>` writes the parity report. On CSE-Policy both agreed on every
  shared verdict (Answer quality 3/3, Meaning match 3/3).
- Before the first public push: the quiz example and its test recordings now hold made-up content (sessions,
  transcripts, people and links); the proof of concept's real content stays private. Masking now also hides
  a key after an id's "@", which GitHub's push protection found in a handoff transcript, and a test scans
  every saved recording for anything not hidden.
- Step E3: framework CI ran in Azure Pipelines for the first time, all green: 333 tests on Windows and on
  Linux with 97% coverage, the six example projects checked, and the wheel tried in a clean venv. It now
  checks all six examples, and docs/ci.md says how to run it on an Azure Repos copy of the repository.
- Step E4: csevals 0.1.0 released. The release pipeline checked the tag, version and changelog, ran the
  tests and published the wheel to a private feed; a clean machine installed it from there. The consumer
  templates now install csevals only from the team's feed and its dependencies from the approved feed, and
  their check half ran green (`pipelines/consumer-check.yml`).
