# Working on csevals

`csevals` tests any Microsoft Copilot Studio agent from data files (TOML and CSV).
Read [docs/how-csevals-works.md](docs/how-csevals-works.md) first: what a run does, why, and where each step's code
is. The original plan, step by step, is kept in [docs/archive/PLAN.md](docs/archive/PLAN.md).

The people who read and change this project are class 12 (CBSE) students. Every file must look like a class 12
student wrote it by hand, and that student must be able to explain every line.

## Ground rules

- The proof of concept in `C:\copilot-evals` is read-only. Never change, move or delete anything there.
- Never open, print or copy a `.env` file. Code reads only the variable names it needs.
- Never print or save tokens, secrets, IDs or e-mail addresses.
- No live calls (agents, judges, Dataverse, Content Safety) except in live steps, and only with `--live` and `CSEVALS_LIVE=1`.
- New packages only with the owner's OK, from the approved feed (`https://packagefeedproxy.microsoft.io/pypi/simple/`),
  pinned in `requirements.lock.txt` or `requirements-dev.lock.txt`.
- Commit or push only when the owner asks.
- The skills live in `csevals/templates/skills`. After changing one, run `.\.venv\Scripts\csevals skills .` to
  update this repository's copies in `.claude/skills` and `.agents/skills` (`tests/test_skills.py` checks them).
  Write them in short, plain sentences, like the rest of the project.

## Write it like a person, not like an AI

No "black box" code: nothing that looks like only an AI would write it. Model new code on the proof of concept's
`agent_chat.py` and `test_02_answer_key_shuffled.py`.

- Short, one-line docstrings that say what the function is for.
- Comments only where a person would add one: to explain *why*, or a step that isn't obvious. Don't repeat the code.
- Number the main steps (`# Step 1: read the cases`) only in functions long enough to need them.
- Write the plain version first. No code "just in case": no extra checks, wrappers, layers, options or error
  classes nobody asked for.
- Name things after what they are (`read_cases`, `send_text`), not `process`, `handle`, `manager` or `utils`.
- No emojis, decorative banners or polished marketing words in code, comments or output.
- If a student couldn't explain a line, rewrite it more simply.

## Keep the code simple (class 12 level)

- Plain functions, `for` loops, `if` statements, lists, dictionaries and files. Join strings with `+`.
  Write counters as `count = count + 1`.
- A few small, clearly named functions instead of one long one. One file for each job, named after it, and
  about 300 lines per file at most.
- Records (a case, a turn, a result) are plain dictionaries.
- Avoid type hints, list comprehensions, lambdas, generators written by hand, decorators, and clever one-liners.
- The only classes are the ones a library needs: DeepEval's judge and metric classes, and the pydantic forms a
  judge fills in.
- `async` code only in the Agents SDK transport and in the judge and metric classes, where the Agents SDK and
  DeepEval need it, with a short comment explaining it.

## Judges must be explainable too

- Every pass or fail has a reason a student can read: which check, what was expected, what was found.
- Plain-code checks come first. An AI judge is used only where a rule can't decide.
- The judge's instructions are written in the project's `rubrics.toml`, and every judge call (question and answer) is
  saved and linked from the report.

## After every change

```powershell
.\.venv\Scripts\csevals selftest
.\.venv\Scripts\ruff check csevals tests
.\.venv\Scripts\ruff format --check csevals tests
```
