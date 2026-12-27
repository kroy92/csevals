---
name: automate-agent-tests
description: Runs csevals tests for a Copilot Studio agent in Azure Pipelines - a check on every pull request and a live run every night - and keeps the tests and their sign-ins up to date. Use when the tests pass and should run without a person.
---

# Automate agent tests

The five skills, in order: setup-agent-tests → explore-agent → write-agent-tests → run-agent-tests →
**automate-agent-tests**. This is the last one.

## Rules

- Run csevals as `csevals`. If that is not found, use `.\.venv\Scripts\csevals`. If neither works, csevals
  is not installed: send the person to
  [Start on a new computer](https://github.com/kroy92/csevals#start-on-a-new-computer).
- Never open, print or copy a `.env` file. Tell the person which names to fill in.
- Ask the person before any live chat (`csevals record`, or `csevals run --live`). It talks to the real agent
  and uses its message limit.
- In the project's files, write IDs, addresses and secrets as `env:NAME`, never as values.
- Some steps only a person can do: publish or share the agent, make app registrations, give consent, sign in.
  List them for the person, then wait.
- After every change to the files, run `csevals check <folder>`.

## Steps

1. **Copy the pipeline templates** from csevals'
   [templates/pipelines](https://github.com/kroy92/csevals/tree/main/templates/pipelines) folder:
   - `csevals-check.yml` runs `csevals check` on every pull request. It needs no secrets.
   - `csevals-live.yml` runs the preflight and a live run, every night or when started by hand. Each case
     becomes a test in the pipeline's Tests tab.
   - `azure-pipelines.example.yml` shows a pipeline that uses both.

2. **Pick a sign-in that needs no person:**
   - an app: `app_azure_pipelines`, through a service connection, with no stored secret;
   - a test user: `user_cached`, on a self-hosted Windows agent where someone ran `csevals signin` once as the
     agent's service account;
   - Direct Line: the token endpoint or the secret, as a secret variable.

   The judge signs in with `auth = "azure_pipelines"`.

3. **List what only the person can do,** then wait: make the service connection, a variable group linked to
   Key Vault with the project's variables, and, for `user_cached`, the agent pool. The live pipeline names each
   variable it needs.

4. **One live run at a time:** run the live stage as a deployment job to an environment with an Exclusive lock,
   so two runs never share the agent's message limit.

5. **Keep the reports:** publish the run's `share` folder as an artifact. Never publish `private`.

6. **Keep the tests up to date:**
   - When the agent changes, record the changed cases again (run-agent-tests, step 1).
   - For each new bug, add a case that would have caught it (write-agent-tests).
   - Remove the cases of features that are gone.

7. **Look after access:** renew test-user sign-ins before they expire (`csevals signin`), rotate secrets, and
   check that each identity still has only the roles it needs.

8. **When the project ends:** remove the test apps, secrets, test users and test data, and delete old run
   folders.

Done when the pull-request check passes and a nightly run ends with an exit code the pipeline shows.

## When you finish

Tell the person, in a few short lines:

- What you did, and which files changed.
- Next: **run-agent-tests**, when a nightly run fails. **write-agent-tests**, for new cases.
- To improve this step: the [CI guide](https://github.com/kroy92/csevals/blob/main/docs/ci.md) has every setting. If a pipeline sign-in fails (exit code 3), use
  **setup-agent-tests**.
- What only they can do now, if anything.
