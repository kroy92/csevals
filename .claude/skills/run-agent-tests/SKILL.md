---
name: run-agent-tests
description: Runs csevals tests on a Copilot Studio agent, reads the results, and fixes or logs each failure; before a release, writes the go or no-go. Use when test cases are written, after a change, or when a run has failed.
---

# Run agent tests

The five skills, in order: setup-agent-tests → explore-agent → write-agent-tests → **run-agent-tests** →
automate-agent-tests. This is the fourth one.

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

1. **Record each case that has no recording.** A replay needs one recording per case. Ask first, then:

   ```powershell
   $env:CSEVALS_LIVE = "1"
   csevals record <folder> --live --case <case_id>
   ```

2. **Replay every case.** This is free and calls nothing: `csevals run <folder>`.

3. **Run live** only when the person says yes. Live runs chat with the real agent and use the judge. Start with
   a few cases, `csevals run <folder> --live --case <case_id>`, then run all of them with
   `csevals run <folder> --live`.

4. **Read the exit code,** the number csevals ends with:

   | Code | It means | Do this |
   |---|---|---|
   | 0 | Every case ended as expected | Go to step 8 |
   | 1 | A case failed | Go to step 5 |
   | 2 | A mistake in a file or in the command | Fix it, then run `csevals check <folder>` |
   | 3 | A sign-in failed | Use setup-agent-tests |
   | 4 | The agent or the judge could not be reached, or too many messages | Wait, lower `[limits] max_messages_per_minute`, run again |
   | 5 | The judge's token budget ran out | Raise `[judge] max_tokens_per_run`, or run fewer cases |

5. **Look at each failing case.** The run's folder is the newest one in `runs\`. Read:
   - the case's line in the output: which check failed, what was expected, what was found;
   - its chat in `share\traces\`;
   - the judge's reason in `share\report.html`.

6. **Decide what it is, then act:**
   - The case is wrong: fix it (write-agent-tests).
   - The agent is wrong: write a short note for the agent's owner with the case id, what was expected and what
     the agent did. Put the bug's id in the case's `known_defect` column until it is fixed.
   - It passes only sometimes (flaky): set `repeats` to 3, or make the check less strict.

7. **If the judge looks wrong:** a judged score below 1.0 is marked "needs review". Read the judge's whole
   question and answer in `private\judge_calls\`, make the rubric's steps clearer or change its threshold, and
   run again.

8. **Before a release:** run live once more on the version that will be published. Compare the results with
   the Must pass list in `test-plan.md`, then write the decision, go or no-go and why, in `signoff.md`, with the
   run folder's name.

Done when the run ends with exit code 0, or every failure is fixed or written down.

## When you finish

Tell the person, in a few short lines:

- What you did, and which files changed.
- Next: **automate-agent-tests**, once the tests pass, to run them every night. Or **write-agent-tests**, to fix
  or add cases.
- To improve this step: the [troubleshooting guide](https://github.com/kroy92/csevals/blob/main/docs/troubleshooting.md) explains every message. If the Copilot Studio skills are
  installed, the Copilot Studio Advisor and Author can help fix the agent itself. `csevals builtin-eval`
  compares the results with Copilot Studio's own evaluation (see the
  [built-in evaluation guide](https://github.com/kroy92/csevals/blob/main/docs/builtin-eval.md)).
- What only they can do now, if anything.
