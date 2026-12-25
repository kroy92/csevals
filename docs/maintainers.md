# Maintainers guide

For whoever changes csevals itself. Read [../AGENTS.md](../AGENTS.md) first: every file must read as if a class 12
student wrote it, with plain functions, loops, lists and dictionaries, about 150 lines a file at most.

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
| Commands | `cli.py` (the list of commands), `cli_run.py` with `pytest_cases.py` (one pytest test per case), `cli_record.py` with `drafts.py`, `cli_report.py`, `cli_signin.py`, `cli_new.py` with `templates\project\`, `doctor.py` |
| A project's files | `project.py` (load), `validate*.py` (check), `selection.py` (which cases a run plays), `settings.py` (`env:` values, DeepEval kept quiet), `variables.py` |
| Talking to agents | `transport_sdk.py` (Agents SDK, the only async code), `transport_directline.py` and `directline_http.py`, `transport_replay.py`, `transport_problems.py` |
| Signing in | `auth_user.py` (test users), `auth_app.py` and `credentials.py` (apps, judges, Dataverse), `sign_in.py` (sign-in cards) |
| Conversations | `journeys.py`, `journey_steps.py`, `cards.py`, `answer_cards.py`, `buttons.py`, `live_chat.py`, `limits.py` |
| What happened | `trace.py`, `trace_features.py`, `trace_tools.py`, `timeline.py` |
| Checks and judges | `checks*.py`, `similarity.py`, `side_effects.py` and `side_effect_rules.py`, `dataverse.py`, `metrics.py`, `metric_tools.py`, `quality.py`, `meaning.py`, `labels.py`, `safety.py`, `judges.py`, `judge_*.py`, `scoring.py`, `deepeval_case.py` |
| Results | `runner.py`, `triage.py`, `exit_codes.py`, `results.py`, `history.py`, `retention.py`, `report*.py`, `junit.py`, `builtin_csv.py`, `builtin_import.py` |
| Safety | `masking.py` (everything printed or saved goes through it), `preflight.py`, `judge_preflight.py`, `judge_ledger.py` (the token budget) |

## Tests

| Fakes in `tests\` | Stand in for |
|---|---|
| `live_fakes.py`, `quiz_fakes.py` | The Agents SDK client (playing a recording, failing on purpose or answering slowly), the judge's scoring, azure-identity, the judge's service |
| `directline_fakes.py` | The Direct Line service, on a clock that moves only when csevals waits |
| `msal_fakes.py` | MSAL and its saved sign-ins (including an expired one) |
| `dataverse_fakes.py` | Dataverse's Web API |
| `judge_fakes.py` | The judges' model clients (a fixed answer, a filled-in form, or a service that is down) |

Recordings of real chats (masked) are in `tests\fixtures\recordings\` and in each example's `recordings` folder;
`test_contract.py` checks they still read as the Agents SDK's activities. Every check also has a test that it can
fail. When you add a test, break the code on purpose once and see the test fail.

## Common changes

- **A new case column**: add it to `validate_cases.py` (and `YES_NO_COLUMNS` or `NUMBER_COLUMNS`), write its check in
  the right `checks_*.py` with a reason that says what was expected and found, then a test and the testers guide.
- **A new sign-in method**: `validate_agent.py` (`AUTH_METHODS`), `validate_sign_in.py` (`METHOD_NEEDS`), the sign-in
  code, `preflight.py`, `doctor.py`, `csevals new` (it works from `METHOD_NEEDS`), a page in `docs\sign-in\`, and
  fault tests.
- **A new judged metric**: a kind in `validate_rubrics.py`, its DeepEval class (the only kind of class allowed
  besides the judges), its instructions in the project's `rubrics.toml`, and a test with `judge_fakes.form_judge`.

## Packages and upgrades

New packages need the owner's OK, come only from the approved feed, and are pinned in `requirements.lock.txt` or
`requirements-dev.lock.txt` (with a range in `pyproject.toml`). Before upgrading the Agents SDK or DeepEval, replay
every example and keep the results; upgrade; replay again and compare. Then record one live chat per transport and
run the contract tests on it.

## Releasing

See [ci.md](ci.md): the version in `csevals\__init__.py`, a CHANGELOG.md heading, and a `v<version>` tag.
