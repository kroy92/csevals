# How csevals works

One page for anyone who wants to understand csevals itself: what it does, why each step is there, and where
the code for each step is. Read it before reading the code.

## The idea

A test is data, not code. A tester describes the agent (`agent.toml`), the conversations (`journeys\*.toml`),
the cases (`cases\*.csv`) and the judged rubrics (`rubrics.toml`). csevals plays each case's chat with the
agent, checks the replies with plain code first (a word that must be there, a card's buttons, the tools the
agent used), asks an AI judge only where a rule can't decide (was the answer grounded? did the quiz go well?),
and writes reports a person and a pipeline can read. Every pass or fail has a reason that says what was
expected and what was found.

A run is offline by default: it replays each case's recording, with the judge's scores saved in it, so
nothing is called. `--live` (with `CSEVALS_LIVE=1`) talks to the real agent and judge.

## One run, step by step

```
csevals run <folder> [--live]                                   cli_run.py
  1. load the files and check them          project.py, validate*.py         any problem: exit 2
  2. choose the cases and their repeats     cli_run.selected_cases
  3. live only: the preflight               preflight.py                     a problem: exit 3, 4 or 5
       variables set, each sign-in gives a token, the judge's service answers, a token budget is set
  4. for each case and repeat               runner.run_case
       a. play the chat                     replay: the recording file
                                            live: live_chat.py, transport_sdk.py or transport_directline.py,
                                                  journeys.py and journey_steps.py, sign_in.py
       b. read what happened                trace.py, trace_tools.py
       c. plain checks                      checks.py, checks_cards.py, checks_tools.py, similarity.py,
                                            checks_custom.py; live: side_effects.py (Dataverse, read only)
       d. judged scores                     replay: saved with the recording
                                            live: metrics.py, metric_classes.py, safety.py, judges.py,
                                                  scoring.py (DeepEval)
       e. triage and the case's status      runner.triage_metric, runner.case_status
       f. save the result and its trace     results.py
  5. flaky repeats, history, the reports    results.py, report.py, report_summary.py, report_html.py
  6. the exit code                          exit_codes.run_code                0 all passed, 1 a case failed
```

With `-n 3`, step 4 runs in three worker processes (Python's `concurrent.futures`), each with its share of the
messages a minute and of the judge's token budget. Agents allow only a few messages a minute, so most
projects run one chat at a time.

## Why each step is there

- **The live switch.** A live run talks to a real agent and judge and may write data, so it needs both
  `--live` and `CSEVALS_LIVE=1`. A typo can't start one.
- **Check the files first.** A mistake in a file (a misspelt column, a secret written out instead of
  `env:NAME`) stops the run before any chat, with the file, the line and a "did you mean" hint.
- **The preflight.** A sign-in that does not work would fail every case. It is checked once, before the
  first chat, and gets its own exit code, so a pipeline can tell it from the agent's failure.
- **Plain checks before judges.** A rule in code always gives the same answer, costs nothing and explains
  itself. A judge is used only for what a rule can't decide, and its instructions are written in the
  project's `rubrics.toml`, never hidden in code.
- **Triage.** A judge score below 1.0 needs a person to read it. If the judge's reason has one of the agent's
  critical phrases (like "even though"), it is a likely defect, and it fails a critical case.
- **Masking.** Everything printed or saved goes through `masking.py`: tokens, secrets, e-mail addresses,
  IDs and the test users' names are hidden. `share\` holds what everyone may read; `private\` holds the whole
  chats and every judge call (question and answer), and is deleted after `keep_private_days`.
- **Exit codes.** 0 passed, 1 the agent failed, 2 a mistake in the test, 3 a sign-in, 4 a service, 5 the
  budget. Codes 2 to 5 come first: with a broken setup the results can't be trusted.

## A project's files

| File | What it says |
|---|---|
| `project.toml` | The agents, the judge and its token budget, `[limits]` (parallel chats, messages a minute, cases that write) and `[privacy]` |
| `agents\<agent>\agent.toml` | How to reach the agent (`[connection]`) and sign in (`[auth]`), and the defaults for its cases |
| `agents\<agent>\cases\*.csv` | One row per case: what to send, and one column per check |
| `agents\<agent>\journeys\*.toml` | Conversations of several steps: send, press, fill, answer_cards, click, sign_in, wait_for_text, end |
| `agents\<agent>\rubrics.toml` | The judged metrics, with the judge's instructions written out |
| `agents\<agent>\side_effects.toml` | Optional: read-only Dataverse queries that check what a chat saved |
| `agents\<agent>\recordings\*.json` | Each case's recorded chat (masked), which a replay plays back |

Values written as `env:NAME` come from environment variables: on a laptop from the project's `.env` file, in a
pipeline from its variables.

## What a run writes

`runs\<time>-<project>\share\` has `run.json` (what ran), `results\<case>.json` (one record per case and
repeat), `traces\` (each chat as a timeline), `summary.md`, `report.html` and `junit.xml`.
`runs\<time>-<project>\private\` has the whole chats, the full traces, and `judge_calls\<case>-1.json`, `-2.json`,
...: every question the judge was asked for that case, and its answer, linked from `report.html`.
`history\results.jsonl` gets every record and `history\trend.csv` one row per run.

A case's record holds: `agent`, `case_id`, `repeat`, `question`, `expected_answer`, `rubric`, `transport`,
`status` (pass, fail, error, xfail for a known defect that failed, xpass for one that passed), `exit_reason`,
`reason` (the first thing a person reads), `needs_review`, `likely_defect`, `severity`, `known_defect`,
`journey` (how the conversation ended), `grades` (each plain check: check, result, reason), `metrics` (each
judged score: name, score, threshold, passed, reason, judge, error, triage), `timing`, `judge_tokens`,
`judge_calls`, `files` (the case's files by sha256), `trace` and `flaky`.

## The modules, in reading order

| Module | Its job | Start with |
|---|---|---|
| `cli.py` | The `csevals` command, `csevals new`, `check`, `signin` and `skills` | `main` |
| `project.py` | Load a project's TOML and CSV files into dictionaries | `load_project`, `text_in` |
| `validate.py`, `validate_basics.py` | Check a loaded project; small checks shared by the others | `load_and_check` |
| `validate_agent.py` | `agent.toml`, and the table of every sign-in method | `AUTH_METHODS`, `check_agent_file` |
| `validate_cases.py` | Journeys and cases files | `check_journeys`, `check_cases` |
| `validate_rubrics.py`, `validate_side_effects.py` | `rubrics.toml` and `side_effects.toml` | `check_metric` |
| `settings.py` | `env:` values, the variables a project uses, DeepEval kept quiet | `get_value`, `quiet_deepeval` |
| `masking.py` | Hide secrets and IDs in everything printed or saved | `mask_text`, `say` |
| `exit_codes.py` | The exit codes, and the "kind: words" problems of a service | `run_code`, `kind_of` |
| `cli_run.py` | `csevals run`: choose the cases, run them (one by one or with `-n`), report | `run_command` |
| `preflight.py` | Check what a live run needs before its first chat | `preflight` |
| `credentials.py`, `auth_user.py` | Sign in as an app, a judge or Dataverse (azure-identity); as the test user (MSAL) | `credential_for`, `get_token` |
| `runner.py` | One case: play, check, score, triage, save | `run_case`, `case_status` |
| `live_chat.py` | Open a live chat in the case's locale and run its journey | `play_live` |
| `transport_sdk.py`, `transport_directline.py` | Talk to the agent: the Agents SDK (async) or Direct Line (REST polling) | `start`, `send` |
| `journeys.py`, `journey_steps.py` | Run a journey's steps; each step sends one thing and keeps the turn | `run_journey`, `run_step` |
| `cards.py`, `sign_in.py` | Read cards and buttons and build what pressing one sends; answer sign-in cards | `press_activity`, `sign_in_step` |
| `trace.py`, `trace_tools.py`, `timeline.py` | What happened in a chat: messages, cards, tools, citations, events, timings | `build_trace` |
| `checks.py`, `checks_cards.py`, `checks_tools.py`, `checks_custom.py`, `similarity.py` | The plain checks, one function per case column | `run_checks`, `CHECKS` |
| `side_effects.py`, `dataverse.py` | Read back what a chat saved in Dataverse (GET only) | `case_grades` |
| `scoring.py` | Turn a chat into a DeepEval test case and score it | `score_chat` |
| `metrics.py` | Build a case's metrics from `rubrics.toml` | `make_metrics` |
| `metric_classes.py`, `safety.py` | Our own metrics: Answer quality, Meaning match, Language, Custom labels, Tool use, Content safety | `measure` |
| `judges.py` | The judge models, their sign-in, the token budget and the saved judge calls | `make_judge`, `LEDGER` |
| `results.py` | A run's folders, saving a case, flaky repeats, deleting old private folders | `save_case` |
| `report.py`, `report_summary.py`, `report_html.py` | The reports, JUnit XML and the history | `write_reports` |
| `cli_record.py`, `cli_report.py`, `doctor.py` | `csevals record` (and its draft row), `report` and `doctor` | `record_command` |
| `builtin.py`, `builtin_eval.py` | Copilot Studio's built-in evaluation: its CSV, its API, the parity report | `make_run` |

`async` code is only in the Agents SDK transport and in the judge and metric classes, because the Agents SDK
and DeepEval need it. The only classes are the ones DeepEval needs: the judges, the metrics, and the forms
(pydantic models) a judge fills in.
