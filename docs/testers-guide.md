# Testers guide

How to test a Copilot Studio agent with csevals, from an empty folder to a report. You write TOML and CSV
files; you never write Python. The three example projects (`examples\quiz`, `examples\policy`,
`examples\classic`) show every part, and each one runs offline from its recordings. With Claude Code, Codex or
GitHub Copilot, five skills walk you through these steps: `csevals skills <folder>` adds them to a folder
(README.md, "Start on a new computer").

## 1. Make a project

```powershell
.\.venv\Scripts\csevals new my-agent --auth directline_token_endpoint
.\.venv\Scripts\csevals check my-agent
```

Pick `--auth` from [sign-in.md](sign-in.md). The new folder has:

| File | What it is |
|---|---|
| `project.toml` | The judge, its token budget, `[limits]` (parallel chats, messages a minute, cases that write) and `[privacy]` |
| `agents\agent\agent.toml` | How to reach and sign in to the agent, and the defaults for its cases |
| `agents\agent\rubrics.toml` | The judged metrics, with the judge's instructions written out |
| `agents\agent\cases\cases.csv` | One row per case |
| `agents\agent\journeys\*.toml` | Conversations of several steps (make the folder when you need one) |
| `agents\agent\side_effects.toml` | Optional: what to read back from Dataverse after a chat |
| `.env.example` | Every variable the files name. Copy it to `.env` and fill it in; `.env` is never committed. |

IDs, users, secrets and addresses are always written as `env:NAME`; `csevals check` refuses them written out.

## 2. Record a first chat

With the agent published, `.env` filled in and `CSEVALS_LIVE=1` set:

```powershell
.\.venv\Scripts\csevals record examples\policy --live --message "How long do I have to return an item?"
```

It prints the chat, saves it (masked) as a recording, and adds a draft row to `draft_cases.csv` with what a plain
check can test. Copy the rows you want into a cases file and keep the checks that matter.

## 3. Write cases

A case is one row. It sends its `message`, or plays its `journey`, then runs every check its columns ask for.
Lists are written with `;`, like `Book a demo; Opening hours`.

| Columns | What they check |
|---|---|
| `expect_text_all`, `expect_text_any`, `expect_text_none`, `expect_regex`, `expect_no_digits` | The agent's words |
| `expected_answer` with `expect_exact`, `text_match_min` or `meaning_match_min` | The answer against the one you expect (exact, close in wording, or same meaning) |
| `expect_greeting`, `expect_fallback`, `expect_handoff`, `expect_end_of_conversation`, `expect_no_error`, `expect_sign_in_card` | Copilot Studio's built-in topics and events |
| `expect_card_heading`, `expect_card_inputs`, `expect_buttons`, `expect_suggested`, `no_card_after` | Adaptive Cards and quick replies |
| `expect_citations`, `expect_citation_source` | Knowledge answers and their sources |
| `tools_all`, `tools_any`, `tools_in_order`, `tools_forbidden`, `tool_args`, `tool_outcome` | Tools the agent's planner used (generative orchestration) |
| `max_first_reply_ms`, `max_turn_ms` | Speed |
| `metrics`, `scenario`, `expected_outcome` | What the judge scores (`none` for no judge) |
| `custom` | Your own checks, written in Python (below) |
| `repeats`, `severity`, `known_defect`, `writes`, `enabled`, `locale`, `expect_language` | How the case runs |

Plain checks decide what can be decided by a rule; the judge (rubrics.toml) scores only what a rule can't. A case
with a `known_defect` is expected to fail; when it passes, the report says so, so the case can be updated.

### Your own checks (custom)

When no column fits, write the check in Python. Put a function in `agents/<agent>/checks.py`. It gets the case
(its columns, as text) and the chat's trace, and gives back `(passed, reason)`:

```python
def check_score_shown(case, trace):
    """The agent showed the learner's score."""
    for turn in trace["turns"]:
        for message in turn["messages"]:
            if "Score:" in message["text"]:
                return True, "The score was shown in turn " + str(turn["index"]) + "."
    return False, "No message showed the score."
```

Then name it in the case's `custom` column, like `custom:check_score_shown` (several with `;`).

- The trace has `turns` (each with its `index`, `messages` with their `text` and `cards`, `suggested_actions` and
  timings), `tool_calls`, `citations` and `events`, as the report's timeline shows them.
- `csevals check` makes sure each name is a function in `checks.py`, without running the file.
- A check that stops with an error is reported as invalid, with the error, and the case's other checks still run.

### What the judge scores (rubrics.toml)

Each `[metric.<name>]` in `rubrics.toml` has a `kind`. `pass_mark` at the top is the threshold of the metrics
that don't set their own.

| `kind` | What it scores | Its settings |
|---|---|---|
| `geval` | A rubric you write out: the judge follows your steps | `name`, `steps`, `params` (the parts of the chat it reads), `threshold` |
| `answer_quality` | Relevance, groundedness, completeness and abstention, like Copilot Studio's General quality | `pass_score` (0 to 100) |
| `meaning_match` | The last answer against the case's `expected_answer`, in meaning | `pass_score`; a case's `meaning_match_min` wins |
| `labels` | Puts one of your labels on the chat, like Copilot Studio's Custom method | `instructions`, `labels` (each with `pass`) |
| `content_safety` | Harmful content, rated by Azure AI Content Safety, or by the judge without an `endpoint` | `categories`, `max_severity` (0 to 7), `endpoint` |
| `tool_use` | The case's `tools_all` or `tools_any` were used (a plain check, no judge) | |
| `builtin` | One of DeepEval's own metrics, named by the table: `turn_relevancy`, `conversation_completeness`, `knowledge_retention`, `role_adherence`, `topic_adherence`, `goal_accuracy`, `deepeval_tool_use`, `turn_faithfulness`, `turn_contextual_relevancy`, `citation_faithfulness` | `threshold` |

The judge is in project.toml `[judges.<name>]`: `provider` is `foundry_gpt` or `foundry_claude` (a model on an
Azure AI Foundry resource, with `reasoning` for GPT) or `azure_openai` (an Azure OpenAI deployment, with
`api_version`); then `url`, `deployment`, `auth` ([sign-in.md](sign-in.md#the-judge-and-dataverse)) and
`parallel_calls`. `[judge] name` picks the one a run uses, and `max_tokens_per_run` is its token budget.

## 4. Journeys

A journey is a list of steps in a TOML file, used by a case's `journey` column. A `{name}` in a step is filled in
from the case's column of that name.

| Step | Example | What it does |
|---|---|---|
| `send` | `send = "Start assessment"` | Types a message |
| `event` | `event = "startConversation"` | Sends an event |
| `press` | `press = "{category}"`, `button = "Continue"` | Picks a card choice by its title and presses a button |
| `fill` | `fill = { name = "Test User" }`, `button = "Book"` | Fills a card's boxes and presses a button |
| `answer_cards` | `answer_cards = "random"` | Answers every card in turn (random, first or scripted) until `stop_when_text` |
| `execute` | `execute = "Approve"` | Presses an Action.Execute button |
| `click` | `click = "Yes"` | Clicks a quick reply or a card button |
| `sign_in` | `sign_in = "sso"` | Answers a sign-in card ([sign-in.md](sign-in.md#sign-in-cards)); with `only_if_asked = true` it does nothing when no card came |
| `wait_for_text` | `wait_for_text = "Slow job finished"`, `timeout_s = 90` | Waits for a reply without sending anything (Direct Line only) |
| `end` | `end = true` | Ends the chat |

Any step can also have `expect_card`, `expect_text`, `stop_when_text`, `abort_if_text` (the test's setup is wrong,
like a test user who already passed: an error, not the agent's failure) and `timeout_s`.

## 5. Run it

```powershell
.\.venv\Scripts\csevals run examples\classic
.\.venv\Scripts\csevals run examples\quiz --case S2
.\.venv\Scripts\csevals run examples\quiz --rubric "R8 Entry routing"
```

Without `--live` a run replays each case's recording, so nothing is called and nothing costs anything. With
`--live` and `CSEVALS_LIVE=1` it first runs the preflight, then chats with the real agent, has the judge score each
chat, and reads back what the chat saved. `-n 3` runs three chats at once, within `[limits] max_parallel_chats`.

## 6. Read the results

Each case gets one line: PASS, FAIL (the agent's failure, with the check and what was expected and found), or ERROR
(a problem with the test or a service, never counted as the agent's failure). The run's `share` folder has
`summary.md`, `report.html` and `junit.xml`, and a timeline of each chat in `traces`. A judged score below 1.0 is
marked "needs review"; when the judge's reason has one of `[triage] critical_phrases`, it is a "likely defect", which
fails a case whose severity is critical. The exit code (README.md) tells a pipeline what to fix first.

```powershell
.\.venv\Scripts\csevals report examples\classic\runs\latest
.\.venv\Scripts\csevals report examples\classic\runs\latest --format builtin-csv
```

The second command writes the results in the columns of Copilot Studio's own evaluation export. To bring an export
from Copilot Studio's Evaluate tab into csevals' reports and trend, use `csevals report <project> --import <file.csv>`.
