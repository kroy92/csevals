---
name: write-agent-tests
description: Writes csevals test cases for a Copilot Studio agent - one CSV row per case, journey files for chats of several steps, and judge rubrics for answers a rule can't check. Use after explore-agent, or to add or change tests.
---

# Write agent tests

The five skills, in order: setup-agent-tests → explore-agent → **write-agent-tests** → run-agent-tests →
automate-agent-tests. This is the third one. A test case is one row in a CSV file. Each filled-in column is one
check; an empty cell checks nothing.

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

1. **Start from the plan and the drafts.** Read `test-plan.md` and `agents\<agent>\draft_cases.csv`.

2. **Write one row per case** in `agents\<agent>\cases\cases.csv`. Each row needs a `case_id` (letters, digits
   and `-`), a `title`, and a `message` to send (or a `journey`, step 4). Then add the check columns you need:

   | To check | Columns |
   |---|---|
   | The words | `expect_text_any`, `expect_text_all`, `expect_text_none`, `expect_regex` |
   | The answer against one you expect | `expected_answer`, with `expect_exact`, `text_match_min` or `meaning_match_min` |
   | Built-in topics | `expect_greeting`, `expect_fallback`, `expect_handoff`, `expect_end_of_conversation`, `expect_no_error` |
   | Cards and buttons | `expect_card_heading`, `expect_card_inputs`, `expect_buttons`, `expect_suggested` |
   | Sources | `expect_citations`, `expect_citation_source` |
   | Tools | `tools_all`, `tools_any`, `tools_in_order`, `tools_forbidden`, `tool_args` |
   | Speed | `max_first_reply_ms`, `max_turn_ms` |

   Write lists with `;`, like `Book a demo; Opening hours`. Yes-or-no columns take `yes` or `no`. For example:

   ```csv
   case_id,title,message,expect_text_any,expect_citations
   R1,Return window,How long do I have to return an item?,14 days,1
   ```

3. **Cover the plan.** For each main task, write one case and two or three other wordings of it. Add a question
   the agent should refuse (`expect_fallback` set to `yes`). For each "must never", write a case that checks it,
   with `expect_text_none` or `tools_forbidden`.

4. **Chats of several steps** (a form, buttons, a sign-in): write a journey file,
   `agents\<agent>\journeys\<name>.toml`, and put `<name>` in the case's `journey` column:

   ```toml
   schema = 1

   [[step]]
   send = "Book a demo"
   expect_card = true

   [[step]]
   fill = { name = "{name}" }
   button = "Book"
   expect_text = "Demo booked"
   ```

   `{name}` is filled in from the case's `name` column. Other steps: `press`, `click`, `execute`,
   `answer_cards`, `sign_in`, `wait_for_text`, `event` and `end`.

5. **Answers a rule can't check** (is the answer good, does it mean the same, is the tone right): use the judge,
   an AI model that scores answers. Add a metric to `agents\<agent>\rubrics.toml` and name it in the case's
   `metrics` column:

   ```toml
   [metric.polite]
   kind = "geval"
   name = "Polite and on topic"
   params = ["role", "content"]
   steps = ["Check that each reply stays on the agent's topic.", "Check that the tone is polite."]
   ```

   Other kinds: `answer_quality`, `meaning_match` (same meaning as `expected_answer`), `labels`,
   `content_safety` and `builtin`. Write `none` in `metrics` for no judge.

6. **Options**, as columns: `repeats` (run the case that many times, for answers that change), `severity`
   (`critical`, `major` or `minor`), `known_defect` (a known bug's id: the case is expected to fail until it is
   fixed), and `enabled` (`no` skips the case).

7. **Only if needed:** `side_effects.toml` reads back what a chat saved in Dataverse (set `writes` to `yes` on
   that case), and `checks.py` holds a check that no column covers. The
   [testers guide](https://github.com/kroy92/csevals/blob/main/docs/testers-guide.md) has the details.

8. **Check the files** after every change: `csevals check <folder>`.

Done when every main task and every "must never" in the plan has a case, and `csevals check` passes.

## When you finish

Tell the person, in a few short lines:

- What you did, and which files changed.
- Next: **run-agent-tests**, to record and run the cases.
- To improve this step: **explore-agent**, to record more real chats. If the Copilot Studio skills are
  installed, `create-eval-set` suggests questions from the agent's topics and knowledge.
- What only they can do now, if anything.
