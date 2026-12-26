"""csevals' exit codes: one for each kind of problem, so a pipeline can tell them apart (PLAN.md step B6).

0  everything passed
1  a case did not pass: the agent's failure
2  config: a mistake in what was asked, in the project's files, or in a case's setup
3  sign-in or preflight: a variable not set, a sign-in that does not work, a judge that is not ready
4  transport: csevals could not talk to the agent or the judge, or was throttled
5  budget: no judge token budget for a live run, or the budget ran out
"""

from csevals.transport_problems import kind_of

PASSED = 0
FAILED = 1
CONFIG = 2
SIGN_IN = 3
TRANSPORT = 4
BUDGET = 5
# The exit code of each kind of error result (its exit_reason, from triage.py).
ERROR_CODES = {
    "setup error": CONFIG,
    "sign-in error": SIGN_IN,
    "transport error": TRANSPORT,
    "throttled": TRANSPORT,
    "judge error": TRANSPORT,
    "budget": BUDGET,
}
# The words a judge's error starts with when the token budget stops it (judges.py), so triage.py can tell.
BUDGET_USED_UP = "The judge token budget is used up"


def first_to_fix(codes):
    """One exit code for several problems. Codes 2 to 5 come first (in that order), then the agent's
    failures: with a broken setup or service the results can't be trusted, so that is fixed first."""
    for code in [CONFIG, SIGN_IN, TRANSPORT, BUDGET, FAILED]:
        if code in codes:
            return code
    return PASSED


def problem_code(text):
    """The exit code of a sign-in's problem: 4 when a service could not be reached, else 3."""
    kind = kind_of(text)
    if kind == "" or kind == "sign-in":
        return SIGN_IN
    return TRANSPORT


def run_code(run_results, pytest_code):
    """The exit code of a finished run, from its results and pytest's exit code."""
    # pytest gives 0 when every case passed and 1 when one did not; its other codes are problems with the run.
    codes = [CONFIG]
    if pytest_code == PASSED or pytest_code == FAILED:
        codes = [pytest_code]
    for result in run_results:
        if result["status"] == "error":
            codes.append(ERROR_CODES.get(result["exit_reason"], CONFIG))
    return first_to_fix(codes)
