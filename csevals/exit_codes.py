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
# The exit code of each kind of error result (its exit_reason, from runner.case_status).
ERROR_CODES = {
    "setup error": CONFIG,
    "sign-in error": SIGN_IN,
    "transport error": TRANSPORT,
    "throttled": TRANSPORT,
    "judge error": TRANSPORT,
    "budget": BUDGET,
}
# The words a judge's error starts with when the token budget stops it (judges.py), so runner.py can tell.
BUDGET_USED_UP = "The judge token budget is used up"


def first_to_fix(codes):
    """One exit code for several problems. Codes 2 to 5 come first (in that order), then the agent's
    failures: with a broken setup or service the results can't be trusted, so that is fixed first."""
    for code in [CONFIG, SIGN_IN, TRANSPORT, BUDGET, FAILED]:
        if code in codes:
            return code
    return PASSED


def journey_error(journey):
    """Why a journey ended as an error: a sign-in problem, another transport problem, or the test's setup."""
    # problem is the kind of a transport's problem (journeys.py); without one, the setup needs fixing.
    problem = journey.get("problem", "")
    if problem == "sign-in":
        return "sign-in error"
    if problem != "":
        return "transport error"
    return "setup error"


def problem_code(text):
    """The exit code of a sign-in's problem: 4 when a service could not be reached, else 3."""
    kind = kind_of(text)
    if kind == "" or kind == "sign-in":
        return SIGN_IN
    return TRANSPORT


def run_code(run_results, stopped):
    """The exit code of a run, from its results. A run stopped with Ctrl+C did not run everything (2)."""
    codes = []
    if stopped:
        codes.append(CONFIG)
    for result in run_results:
        # A known defect that fails (xfail) is expected. One that passes (xpass) fails the run: the defect may
        # be fixed, so the case should be updated.
        if result["status"] == "fail" or result["status"] == "xpass":
            codes.append(FAILED)
        if result["status"] == "error":
            codes.append(ERROR_CODES.get(result["exit_reason"], CONFIG))
    return first_to_fix(codes)
