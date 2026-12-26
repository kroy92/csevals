# csevals

Test any Microsoft Copilot Studio agent from data files: conversations, Adaptive Cards, tools, judges and reports.
Testers write TOML and CSV files; they never need to write Python.

**Status:** see [PLAN.md](PLAN.md). Milestone M1 is complete (proven live on the quiz example), and three sample agents are proven live: CSE-Policy (a knowledge agent over Direct Line, `examples\policy`), CSE-Classic (classic topics, cards, handoff and a slow tool over Direct Line, `examples\classic`) and CSE-Orders (tools with their arguments and outcomes, a Dataverse table, child and connected agents, over the Agents SDK, `examples\orders`). CSE-Copilot (the Microsoft Copilot harness, `examples\copilot`) is proven live as a signed-in user; its app-only entry waits for the environment to allow app-only access. CSE-Secure (sign-in cards answered by SSO over Direct Line and over the Agents SDK, `examples\secure`) is proven live. Copilot Studio's own evaluation runs from csevals too (`csevals builtin-eval`), and on CSE-Policy it agreed with csevals on every shared verdict ([docs/builtin-eval.md](docs/builtin-eval.md)). See [docs/test-agents.md](docs/test-agents.md) and [docs/sample-agents.md](docs/sample-agents.md). The guides, `csevals new`, and the security review (fault tests and a secret scan) are done; the Azure Pipelines files are written but not yet run in Azure DevOps. Start with [docs/testers-guide.md](docs/testers-guide.md).

## Set up (Windows, PowerShell)

Packages come only from the approved feed (`https://packagefeedproxy.microsoft.io/pypi/simple/`).

```powershell
C:\Python313\python.exe -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt -r requirements-dev.lock.txt
.\.venv\Scripts\python.exe -m pip install -e . --no-deps
```

## Commands

| Command | What it does |
|---|---|
| `csevals --version` | Prints the framework version. |
| `csevals new <folder> --auth directline_token_endpoint` | Makes a new project to edit: a judge, one agent set up for the chosen sign-in method (any of the ten), a rubric, two cases, `.env.example` (the variables to fill in) and `.gitignore`. |
| `csevals check <folder>` | Checks a project's files for mistakes; nothing is sent anywhere. Try `csevals check examples\quiz`. With `--preflight` it also checks what a live run needs, without opening a chat: every variable set (from the project's `.env` or the pipeline), each agent's sign-in giving a token, the judge's settings and sign-in, and a judge token budget. |
| `csevals run <folder>` | Replays each case's recorded chat (`--replay` is the default), checks and scores it, and saves the results in `runs\` and `history\`. Nothing is called. It also deletes the `private\` folders (whole chats, judge calls) of runs older than project.toml's `[privacy] keep_private_days`; their reports stay. Then prints a summary and writes the reports into the run's `share\` folder: `summary.md`, `report.html` (open it in a browser) and `junit.xml`. Choose cases with `--case S1`, `--agent quiz` or `--rubric "R1 Quiz flow"`; `-n 3` uses 3 parallel workers. Its exit code is in the table below. Try `csevals run examples\quiz --case S2`. With `--live` (and `CSEVALS_LIVE=1`) it runs the preflight, then chats with the real agent as the test user, has the project's judge score each chat, and reads back from Dataverse what each chat saved (the agent's `side_effects.toml`). |
| `csevals report <run folder>` | Writes a finished run's `summary.md`, `report.html` and `junit.xml` again. `runs\latest` means the newest run, for example `csevals report examples\quiz\runs\latest`. With `--format builtin-csv` it writes `share\builtin.csv` instead, in the columns of Copilot Studio's evaluation export. With `--compare <built-in run folder>` it writes `share\parity.md`: the run's verdicts next to a built-in evaluation run's, method by method ([docs/builtin-eval.md](docs/builtin-eval.md)). |
| `csevals report <project folder> --import <file.csv>` | Turns an export from Copilot Studio's Evaluate tab into a csevals run, with its reports and a row in the trend. |
| `csevals builtin-eval <folder> --agent A --testset "name" --live` | Runs a test set of Copilot Studio's own evaluation through the Power Platform API (needs `CSEVALS_LIVE=1`; the draft agent unless `--published`), and makes a csevals run of its results, with its reports and a row in the trend. `--export <file.csv>` instead writes the agent's one-message cases as a test set to import. Set up in [docs/builtin-eval.md](docs/builtin-eval.md). |
| `csevals record <folder> --live --message "Hello"` | Chats once with the real agent (needs `CSEVALS_LIVE=1`), prints the chat, saves it masked as the recording `csevals run --replay` plays back, and adds a draft row to the agent's `draft_cases.csv` with what a plain check can test (quick replies, cards, citations, tools, built-in events). `--case S1` plays one of the agent's cases instead; `--agent A` picks the agent when a project has several. Nothing is judged. |
| `csevals signin <folder>` | Signs in once as each agent's test user (agents set to "Authenticate with Microsoft", and agents that answer sign-in cards by SSO; an Agents SDK entry with SSO signs in twice), with a device code or a browser window, and saves the sign-in encrypted on this computer for later runs. `--agent quiz` signs in one agent only. |
| `csevals doctor <folder>` | Shows what csevals would use, without calling anything or printing any value: the versions, each agent's transport and sign-in (and the credential it means), the judge's sign-in, and whether each environment variable the project names is set. Exit code 0: all set; 3: some are not. |
| `csevals selftest` | Runs the framework's own offline tests. Extra words go to pytest, for example `csevals selftest -k cli`. |

Plain `pytest` is safe too: tests marked `live` are always left out unless you ask for them.

## Exit codes

Every command ends with one of these, so a pipeline can tell the problems apart. When a run has several,
codes 2 to 5 come first (in that order), then 1: with a broken setup or service the results can't be trusted.

| Code | Meaning |
|---|---|
| 0 | Everything passed. |
| 1 | A case did not pass: the agent's failure. |
| 2 | A mistake in what was asked, in the project's files, or in a case's setup (like a missing recording). |
| 3 | Sign-in or preflight: a variable not set, a sign-in that does not work, a judge that is not ready. |
| 4 | Transport: csevals could not talk to the agent or the judge, or was throttled. |
| 5 | Budget: a live run without a judge token budget, or a budget that ran out. |

## Files

| File | Purpose |
|---|---|
| `PLAN.md` | The approved plan, step by step. |
| `AGENTS.md` | Rules for anyone (person or AI) changing this repository. |
| `pyproject.toml` | Package definition, the `csevals` command, dependency ranges. |
| `requirements.lock.txt` | Exact runtime versions (the proof of concept's versions). |
| `requirements-dev.lock.txt` | Exact versions of the development tools (coverage, ruff, twine). |
| `pytest.ini` | Offline-by-default test settings. |
| `ruff.toml` | Lint and format rules. |
| `CHANGELOG.md` | What changed in each version. |
| `docs/testers-guide.md` | How to test an agent: make a project, record a chat, write cases and journeys, run, read the results. |
| `docs/sign-in/` | One page for each way of signing in to an agent (and for the judge and Dataverse): Copilot Studio and Entra ID steps, settings, least access. |
| `docs/troubleshooting.md` | Each exit code's messages and what to do about them. |
| `docs/ci.md` | Azure Pipelines for csevals itself and for projects that use it. |
| `docs/maintainers.md` | For whoever changes csevals: where things are, the tests and their fakes, common changes, releases. |
| `docs/test-agents.md` | What you set up by hand for the phase D sample agents: portal, Entra ID and `.env` steps. |
| `docs/sample-agents.md` | What each sample agent contains, what it proves, and its cases. |
| `docs/builtin-eval.md` | Copilot Studio's own evaluation run from csevals, and the parity report. |
| `docs/security.md` | What csevals keeps safe, threat notes for each sign-in method, and the tests that prove it. |
| `pipelines/framework-ci.yml`, `pipelines/release.yml` | Azure Pipelines for csevals itself: lint, tests, coverage and the wheel on every pull request; publishing on a `v*` tag. |
| `templates/pipelines/` | Pipeline steps for projects that use csevals: `csevals-check.yml` (every pull request), `csevals-live.yml` (nightly or by hand), and an example pipeline that uses both. |

## Licence

MIT: see [LICENSE](LICENSE).
