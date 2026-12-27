---
name: explore-agent
description: Records real chats with a Copilot Studio agent through csevals, to see what it really sends before writing tests - its words, cards, buttons, sources, tools and timing. Use after setup-agent-tests, or when the agent has changed.
---

# Explore the agent

The five skills, in order: setup-agent-tests → **explore-agent** → write-agent-tests → run-agent-tests →
automate-agent-tests. This is the second one. Real chats show what the agent really does, so the tests check
the right things.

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

1. **Ask first.** Tell the person you will chat with the real agent, and how many chats. Wait for a yes.

2. **Turn on live mode** in this terminal: `$env:CSEVALS_LIVE = "1"` in PowerShell, or
   `export CSEVALS_LIVE=1` in bash.

3. **Record one chat for each main task** in `test-plan.md`, and one question the agent should refuse:

   ```powershell
   csevals record <folder> --live --message "How do I return an item?"
   ```

   Leave a few seconds between chats: trial agents allow only about 10 messages a minute.

4. **Write down what came back.** In `test-plan.md`, under a heading What the agent does, note for each chat:
   - its words, and the sources it cited;
   - cards: their heading, their boxes and their buttons;
   - quick replies (the buttons it suggests);
   - the tools it used, and what it sent them (shown only when csevals talks through the Agents SDK);
   - a handoff to a person, or the end of the chat;
   - how long the reply took.

5. **Read the draft rows.** Each recording adds a row to `agents\<agent>\draft_cases.csv` with what a plain check
   could test. They are the start of the test cases.

6. **Update the plan** if the agent does something the plan did not expect, or misses a task.

Done when every main task in the plan has a recording.

## When you finish

Tell the person, in a few short lines:

- What you did, and which files changed.
- Next: **write-agent-tests**, to turn these chats into test cases.
- To improve this step: run this skill again for other wordings and edge cases. If the Copilot Studio skills
  are installed, `chat-directline` or `chat-sdk` can ask a quick one-off question without saving anything.
- What only they can do now, if anything.
