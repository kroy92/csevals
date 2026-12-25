# CI guide (Azure Pipelines)

Two kinds of pipeline use csevals: the ones that build csevals itself, and the ones in a repository that tests its
own agent with csevals. None of them have been run in Azure DevOps yet: they need an organization, a project and a
feed (PLAN.md section 12, questions 1 and 12).

## csevals itself

| Pipeline | When | What it does |
|---|---|---|
| `pipelines\framework-ci.yml` | Every pull request to main, and main itself | Lint and format checks, the offline tests under coverage (at least 85%), the example projects checked, on Windows and Linux; builds the wheel, installs it in a clean venv, makes a project with `csevals new` and checks it. |
| `pipelines\release.yml` | A tag like `v0.1.0` | Checks that the tag, `csevals\__init__.py` and a `## 0.1.0` heading in CHANGELOG.md agree, runs the tests, builds the wheel and publishes it to the feed with twine. |

Set up once: create both pipelines from their YAML files, add a branch policy on main that needs framework CI to
pass, and give the project's Build Service the **Feed Publisher (Contributor)** role on the feed. Packages come
only from the approved feed (`PIP_INDEX_URL` in both files).

To release: set the version in `csevals\__init__.py`, give it a heading in CHANGELOG.md (replace "unreleased" with
the date), merge, then tag that commit `v<version>` and push the tag.

## A repository that tests its agent

`templates\pipelines\` has two step templates and an example pipeline that uses them
(`azure-pipelines.example.yml`):

| Template | When | What it does |
|---|---|---|
| `csevals-check.yml` | Every pull request | Installs csevals from the feed and runs `csevals check` on the project. No secrets. |
| `csevals-live.yml` | Nightly, or started by hand | Runs the preflight, then `csevals run --live`; each case becomes a test in the Tests tab, and the run's `share` folder (never `private`) is kept as an artifact. |

The live template gets the project's variables by name (`variables:` parameter), because Azure Pipelines gives a
script its secret variables only when they are named. Keep them in a variable group linked to Key Vault.
Run the live stage as a deployment job to an environment with an **Exclusive lock** check, so only one live run talks
to an agent at a time and its message limits hold.

| The agent's sign-in | What the live pipeline needs |
|---|---|
| Direct Line (`directline_token_endpoint`, `directline_secret`) | Any agent pool; the token endpoint or secret as a secret variable. |
| A signed-in test user (`user_cached`) | A self-hosted Windows agent whose service account ran `csevals signin` once; the saved sign-in is encrypted for that account. |
| An app (`app_azure_pipelines`) | Any agent pool; a service connection with workload identity federation, its ids as variables. No stored secret. |
| Judge and Dataverse (`azure_pipelines`) | The same kind of service connection, with only the roles in [sign-in/judge-and-dataverse.md](sign-in/judge-and-dataverse.md). |

Each pipeline run starts with an empty `history`, so the trend in its report has one row. Keep the trend with the
reports artifacts, or run live from one self-hosted agent whose workspace is kept.

To try the steps of a live run on your own computer first:

```powershell
.\.venv\Scripts\csevals doctor examples\policy
.\.venv\Scripts\csevals check examples\policy --preflight
.\.venv\Scripts\csevals run examples\policy
```
