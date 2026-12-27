# Maintainers guide

For whoever changes csevals itself. Read [../AGENTS.md](../AGENTS.md) first: every file must read as if a class 12
student wrote it, with plain functions, loops, lists and dictionaries, about 300 lines a file at most. Then
[how-csevals-works.md](how-csevals-works.md): what a run does, step by step, and which module does each step.

## After every change

```powershell
.\.venv\Scripts\csevals selftest
.\.venv\Scripts\ruff check csevals tests
.\.venv\Scripts\ruff format --check csevals tests
```

`csevals selftest -k <word>` runs only the tests whose names have that word, like `-k faults` or `-k docs`.
The tests never call anything: fakes stand in for every service (below), and `CSEVALS_LIVE` is never set.

## Where things are

| Area | Files in `csevals\` |
|---|---|
| Commands | `cli.py` (the list of commands, `new`, `check`, `signin`, `skills`, `selftest`), `cli_run.py`, `cli_record.py`, `cli_report.py`, `doctor.py`, `builtin_eval.py`; the template of `csevals new` is in `templates\project\`, and the skills that `csevals skills` copies are in `templates\skills\` |
| A project's files | `project.py` (load), `validate.py` and `validate_*.py` (check; `validate_agent.py` has the table of sign-in methods), `settings.py` (`env:` values, the variables a project uses, DeepEval kept quiet) |
| Talking to agents | `transport_sdk.py` (Agents SDK), `transport_directline.py` (Direct Line), `live_chat.py` |
| Signing in | `auth_user.py` (test users, MSAL), `credentials.py` (apps, judges, Dataverse: azure-identity), `sign_in.py` (sign-in cards) |
| Conversations | `journeys.py`, `journey_steps.py` (the steps, `answer_cards`, message pacing), `cards.py` (cards and buttons) |
| What happened | `trace.py`, `trace_tools.py`, `timeline.py` |
| Checks | `checks.py` (text and built-in features, and the list of every check column), `checks_cards.py`, `checks_tools.py`, `checks_custom.py`, `similarity.py`, `side_effects.py` and `dataverse.py` |
| Judges | `judges.py` (the judge models and their ledger: tokens, budget, saved calls), `metrics.py`, `metric_classes.py`, `safety.py`, `scoring.py` |
| Results | `runner.py` (one case, and its triage), `exit_codes.py`, `results.py`, `report.py` (with JUnit and the history), `report_summary.py`, `report_html.py`, `builtin.py` |
| Safety | `masking.py` (everything printed or saved goes through it), `preflight.py` |

## Tests

There is one test file for each module (`tests\test_judges.py` for `judges.py`), and a few that test a whole run:
`test_live_run.py`, `test_faults.py`, `test_secret_scan.py`, `test_docs.py` (every command in the docs) and
`test_contract.py`.

| Fakes in `tests\` | Stand in for |
|---|---|
| `agent_fakes.py` | The Agents SDK client (playing a recording, failing on purpose or answering slowly), and a clock for message pacing |
| `directline_fakes.py` | The Direct Line service, on a clock that moves only when csevals waits |
| `replay_transport.py` | A transport that plays a recorded chat, for journey tests |
| `sign_in_fakes.py` | MSAL and its saved sign-ins (including an expired one), azure-identity credentials, and sign-in cards |
| `judge_fakes.py` | The judges' model clients (a fixed answer, a filled-in form, or a service that is down), made-up scores, and the judge's service |
| `dataverse_fakes.py` | Dataverse's Web API |
| `quiz_fakes.py`, `run_helpers.py`, `check_chats.py` | The quiz example ready for a live run, copies of the examples, and small made-up chats |

Recordings of real chats (masked) are in `tests\fixtures\recordings\` and in each example's `recordings` folder;
`test_contract.py` checks they still read as the Agents SDK's activities. Every check also has a test that it can
fail. When you add a test, break the code on purpose once and see the test fail.

## Common changes

- **A new case column**: add it to `validate_cases.py` (and `YES_NO_COLUMNS` or `NUMBER_COLUMNS`), write its check in
  `checks.py` (or `checks_cards.py`, `checks_tools.py`) with a reason that says what was expected and found, add it
  to `CHECKS`, then a test and the testers guide.
- **A new sign-in method**: a row in `validate_agent.AUTH_METHODS` (what it needs and what it signs in with;
  `csevals new` and `csevals doctor` read it from there), the sign-in code, `preflight.py`, a section in
  `docs\sign-in.md`, and fault tests.
- **A new judged metric**: a kind in `validate_rubrics.py`, its class in `metric_classes.py` (the only kind of class
  allowed besides the judges), its instructions in the project's `rubrics.toml`, and a test with
  `judge_fakes.form_judge`.
- **A skill**: change it in `csevals\templates\skills\`, then run `csevals skills .` to update this repository's
  copies in `.claude\skills\` and `.agents\skills\`. `tests\test_skills.py` checks each skill's name, the skills
  it hands over to, and that the copies match.

## Packages and upgrades

New packages need the owner's OK, come only from the approved feed, and are pinned in `requirements.lock.txt` or
`requirements-dev.lock.txt` (with a range in `pyproject.toml`). Before upgrading the Agents SDK or DeepEval, replay
every example and keep the results; upgrade; replay again and compare. Then record one live chat per transport and
run the contract tests on it.

## Releasing

See [ci.md](ci.md): the version in `csevals\__init__.py`, a CHANGELOG.md heading, and a `v<version>` tag.
