# Copilot Studio's own evaluation, next to csevals

`csevals builtin-eval` runs a test set of Copilot Studio's built-in evaluation (the agent's **Evaluation** tab)
through the Power Platform API. Its results become a csevals run, with the usual reports and a row in the
trend. `csevals report --compare` then puts the built-in verdicts next to csevals' own for the same questions:
the **parity report**.

## Set up once

1. An app registration for the evaluation API, for example `csevals evaluation` (**Single tenant**):
   - **Authentication** > **Add a platform** > **Mobile and desktop applications** > `http://localhost`, and
     **Allow public client flows**: Yes.
   - **API permissions** > **Add a permission** > **APIs my organization uses** > **Power Platform API** >
     **Delegated permissions**: `CopilotStudio.MakerOperations.Read` and `CopilotStudio.MakerOperations.ReadWrite`.
     Then **Grant admin consent**.
2. The maker who runs the evaluations (`user` below) must be able to edit the agent.
3. The Azure CLI signed in to the agent's tenant (`az login --tenant <tenant id> --allow-no-subscriptions`):
   csevals reads each test case's question from Dataverse with it, read only, as it does for side effects.
4. A test set. Write the agent's one-message cases as the CSV Copilot Studio imports:

```powershell
.\.venv\Scripts\csevals builtin-eval examples\policy --agent policy --export policy-testset.csv
```

   In Copilot Studio: the agent > **Evaluation** > **Create a test set** (or **New evaluation**) > **Single
   response** > upload the file. Give it a name, choose its test methods, and **Save**. The import takes only
   the question and the expected answer; the methods are chosen there. For the CSE-Policy example: **Answer
   quality**, and **Meaning match** with pass score 50 (csevals' `same_meaning` uses 50 too).

## agent.toml

```toml
# For csevals builtin-eval (docs/builtin-eval.md).
[builtin_eval]
environment_id = "env:POLICY_ENVIRONMENT_ID"
bot_id = "env:POLICY_BOT_ID"                 # the agent's id, in its address: .../bots/<id>/...
tenant_id = "env:POLICY_TENANT_ID"
client_id = "env:POLICY_EVAL_CLIENT_ID"      # the app from step 1
user = "env:POLICY_MAKER"
dataverse_url = "env:POLICY_DATAVERSE_URL"   # like https://org1234.crm.dynamics.com
```

## Run it

```powershell
$env:CSEVALS_LIVE = "1"
.\.venv\Scripts\csevals builtin-eval examples\policy --agent policy --testset "csevals parity" --live
```

The first time it shows a device code: sign in as the maker. Then csevals finds the test set by its name,
runs it on the agent's draft (`--published` runs the published agent), reads the run every 20 seconds until
it has finished (a few minutes), reads each test case's question from Dataverse, and makes a run of agent
`builtin`, with cases Q1, Q2 and so on. Each method keeps the built-in judge's words and what it found, like
"abstention Yes; relevance NA; completeness No". A method's Error makes its case an error, not a failure.

## The parity report

```powershell
.\.venv\Scripts\csevals report examples\policy\runs\<csevals run> --compare examples\policy\runs\<built-in run>
```

It writes `share\parity.md` in the csevals run. For each method both runs used on a question (csevals' checks
and metrics carry the built-in names: Answer quality is GeneralQuality, Meaning match is CompareMeaning, a
keyword check is AnyKeywordMatch, a tool check is CapabilityUse), it counts the same and the different
verdicts, and lists each difference with both reasons. Only Pass and Fail count; an Error or Invalid is a
problem with the test, not a verdict. A case that csevals ran more than once counts by its first repeat.

## What the parity run on CSE-Policy showed (25 December 2026)

| Method | Judged by both | Same verdict | Different |
|---|---|---|---|
| GeneralQuality | 3 | 3 | 0 |
| CompareMeaning | 3 | 3 | 0 |

- **The published agent failed in the built-in evaluation.** With `--published`, every answer was
  "Something unexpected happened... Error code: SystemError"; the same test set on the draft passed. csevals'
  own chats with the published agent passed at the same time. So csevals runs the draft unless asked.
- **A correct refusal fails General quality.** "What is the capital of France?" was declined, as CSE-Policy
  should, and the built-in method failed it (abstention Yes). csevals judges a refusal with role adherence
  and the fallback check instead, so that question has no method in common.
- **The API gives no question and no answer text**, only each test case's id and the methods' results. The
  questions come from the test cases' Dataverse rows (`botcomponents`); the answers are only in Copilot
  Studio and in its export, which `csevals report <project> --import <file.csv>` reads.
- Microsoft's limits: one run at a time, 20 runs per agent a day, and each run uses Copilot Credits.
