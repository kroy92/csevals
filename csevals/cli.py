"""The csevals command: show the version, check, run, record or report on a project, or test the framework."""

import sys
from pathlib import Path

import csevals
from csevals import (
    builtin_eval,
    cli_new,
    cli_record,
    cli_report,
    cli_run,
    cli_signin,
    doctor,
    exit_codes,
    masking,
    preflight,
    validate,
)

# The folder with pyproject.toml, pytest.ini and the tests.
FRAMEWORK_FOLDER = Path(__file__).resolve().parent.parent

HELP_TEXT = """csevals: test Copilot Studio agents from data files.

Commands:
  csevals --version            show the version
  csevals new <folder>         make a new project to edit (--auth directline_secret: how the agent signs in)
  csevals check <folder>       check a project's files for mistakes (nothing is sent anywhere)
      --preflight              also check the variables, sign-ins, judge and budget a live run needs
  csevals run <folder>         replay each case's recording, check and score it, and save the results
      --case S1 --agent quiz --rubric "R1 Quiz flow"   run only those (--case and --agent can repeat)
      -n 3                     use 3 parallel workers
      --live                   chat with the real agent and judge (needs CSEVALS_LIVE=1; preflight first)
  csevals report <run folder>  write a run's summary.md, report.html and junit.xml again
                               (runs/latest means the newest run)
      --format builtin-csv     write share/builtin.csv instead, in the built-in evaluation's export columns
      --compare <run folder>   write share/parity.md: its verdicts next to a built-in evaluation run's
  csevals report <project folder> --import <file.csv>
                               make a run from a built-in evaluation export, for the report and trend
  csevals builtin-eval <folder> --agent A --testset "name" --live
                               run a test set in Copilot Studio's own evaluation (needs CSEVALS_LIVE=1)
                               and make a csevals run of its results (--published: the published agent)
      --export <file.csv>      instead, write the agent's one-message cases as a test set to import
  csevals record <folder> --live --message "Hello"
                               chat once with the real agent (needs CSEVALS_LIVE=1), save the chat as a
                               recording and add a draft case row (--case S1 plays a case; --agent A)
  csevals signin <folder>      sign in once as each agent's test user (--agent quiz for one agent)
  csevals doctor <folder>      show the versions, each sign-in and its credential, and which variables are set
  csevals selftest             run the framework's own offline tests
"""


def run_check(words):
    """csevals check <folder> [--preflight]: list the problems in the project's files, and with --preflight
    also check what a live run needs (variables, sign-ins, judge, budget), without opening a chat."""
    if len(words) == 0 or len(words) > 2 or (len(words) == 2 and words[1] != "--preflight"):
        print("Usage: csevals check <project folder> [--preflight]")
        return exit_codes.CONFIG
    loaded, problems, summary = validate.load_and_check(words[0])
    for problem in problems:
        masking.say(problem)
    if loaded is None:
        masking.say(validate.how_many(len(problems), "problem") + " found.")
        return exit_codes.CONFIG
    masking.say("OK: " + summary)
    if len(words) == 1:
        return exit_codes.PASSED
    return preflight.run_preflight(loaded, sys.stdin.isatty())


def selftest_words(extra_words):
    """The words pytest gets: our settings file, the tests folder, then anything the user added."""
    settings_file = str(FRAMEWORK_FOLDER / "pytest.ini")
    tests_folder = str(FRAMEWORK_FOLDER / "tests")
    return ["-c", settings_file, "--rootdir", str(FRAMEWORK_FOLDER), tests_folder] + extra_words


def run_selftest(extra_words):
    """Run the offline tests with pytest and return its exit code (0 means all passed)."""
    if not (FRAMEWORK_FOLDER / "tests").is_dir():
        print("No tests folder in " + str(FRAMEWORK_FOLDER) + ". Run selftest from the framework folder.")
        return 2
    import pytest  # only the framework's own tests need pytest, so it is not loaded for the other commands

    return int(pytest.main(selftest_words(extra_words)))


def main(words=None):
    """Run the command typed after csevals and return its exit code."""
    if words is None:
        words = sys.argv[1:]
    # On Windows, printing into a pipe (like a pipeline's log) uses an old code page without arrows and many
    # other characters that judges and agents write. Print "?" for those instead of stopping with an error.
    sys.stdout.reconfigure(errors="replace")

    if len(words) == 0:
        print(HELP_TEXT)
        return 2

    command = words[0]
    if command == "--version":
        print("csevals " + csevals.__version__)
        return 0
    if command == "--help" or command == "-h":
        print(HELP_TEXT)
        return 0
    # Each command, and the function that runs it with the words typed after it.
    commands = {
        "new": cli_new.new_command,
        "check": run_check,
        "run": cli_run.run_command,
        "report": cli_report.report_command,
        "builtin-eval": builtin_eval.builtin_eval_command,
        "record": cli_record.record_command,
        "signin": cli_signin.run_signin,
        "doctor": doctor.doctor_command,
        "selftest": run_selftest,
    }
    if command in commands:
        return commands[command](words[1:])

    print("Unknown command: " + command)
    print(HELP_TEXT)
    return 2
