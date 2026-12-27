---
name: setup-agent-tests
description: Start here to test a Copilot Studio agent with csevals. Plans what to test, makes the test project and gets every sign-in working. Use when someone wants to test or evaluate an agent and has no csevals project yet, or when a sign-in stops working.
---

# Set up agent tests

The five skills, in order: **setup-agent-tests** → explore-agent → write-agent-tests → run-agent-tests →
automate-agent-tests. This is the first one. It ends when csevals can sign in to the agent and to the judge.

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

1. **Look for a project.** A csevals project is a folder with a `project.toml` file. If there is one, run
   `csevals check <folder>`, fix what it reports, and go to step 8.

2. **Ask what to test.** Ask the person:
   - What does the agent do, in one sentence?
   - What are its main tasks?
   - What must it never do? (For example: answer questions off its topic, promise a refund, use a certain tool.)
   - Which tasks must always pass before it can be released?

3. **Find out how to reach the agent.** Ask the person to look in Copilot Studio at the agent's
   Settings > Security > Authentication, and at "Require secured access". Then pick the sign-in method:

   | The agent in Copilot Studio | Method |
   |---|---|
   | No authentication, "Require secured access" off | `directline_token_endpoint` |
   | No authentication, "Require secured access" on | `directline_secret` |
   | Authenticate with Microsoft | `user_device_code` (on a laptop) or `user_cached` (in a pipeline) |
   | Authenticate manually, with a sign-in card in the chat | `directline_secret`, then `[auth] sign_in` (see the [sign-in guide](https://github.com/kroy92/csevals/blob/main/docs/sign-in.md)) |
   | Built on the Microsoft Copilot harness and shared with an app | `app_certificate`, or another `app_` method |

4. **Make the project** in a new folder, named after the agent:

   ```powershell
   csevals new <folder> --auth <method>
   ```

5. **Write the plan.** In the project folder, write `test-plan.md` with the answers from step 2, under four
   headings: What the agent does, Main tasks, Must never, Must pass. Add a fifth heading, Check by hand, for
   what csevals can't test: Teams-only or Microsoft 365 Copilot-only behaviour, and voice. Copy the one-sentence
   answer into `chatbot_role` in `agents\agent\agent.toml`.

6. **List what only the person can do,** then wait until they say it is done:
   - Publish the agent. csevals talks to the published agent.
   - Share the agent with the test user or app, if the method uses one.
   - For a test user or an app: make the app registration and give consent (the [sign-in guide](https://github.com/kroy92/csevals/blob/main/docs/sign-in.md) has the steps).
   - Copy `.env.example` to `.env` in the project folder and fill in every value.

7. **Set up the judge.** The judge is an AI model that scores answers a rule can't check. In `project.toml`,
   under `[judges.main]`, set `provider` (`foundry_gpt`, `foundry_claude` or `azure_openai`), `url` as
   `env:JUDGE_FOUNDRY_URL`, the model's `deployment` name, and `auth = "azure_cli"` on a laptop. Set
   `[judge] max_tokens_per_run`, the most tokens one run may use. Keep `[limits] max_messages_per_minute` at 8
   or lower on a trial environment. With `azure_cli`, the person runs `az login --tenant <tenant id>` once.

8. **Check that it all works,** without chatting:

   ```powershell
   csevals check <folder>
   csevals doctor <folder>
   csevals signin <folder>
   csevals check <folder> --preflight
   ```

   `csevals signin` is only for the `user_` methods. `doctor` shows which values are set, never the values.
   If the preflight ends with exit code 3, a sign-in failed: the
   [troubleshooting guide](https://github.com/kroy92/csevals/blob/main/docs/troubleshooting.md) says what to fix.

Done when `csevals check <folder> --preflight` ends with exit code 0.

## When you finish

Tell the person, in a few short lines:

- What you did, and which files changed.
- Next: **explore-agent**, to record real chats and see what the agent really does.
- To improve this step: if the Copilot Studio skills are installed, `detect-mode` can read the agent's sign-in
  setting for you; the [sign-in guide](https://github.com/kroy92/csevals/blob/main/docs/sign-in.md) explains every method in detail.
- What only they can do now, if anything.
