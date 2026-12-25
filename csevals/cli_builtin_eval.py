"""csevals builtin-eval: run an agent's test set in Copilot Studio's own evaluation and make a csevals run of
its results, or write the CSV a test set is made from (builtin_eval.py, PLAN.md D9)."""

import csv
import io
import os
from pathlib import Path

from azure.core.exceptions import ClientAuthenticationError

from csevals import (
    auth_user,
    builtin_eval,
    builtin_run,
    cli_report,
    exit_codes,
    masking,
    settings,
    validate,
    variables,
)
from csevals.validate_cases import text_in

USAGE = (
    "Usage: csevals builtin-eval <project folder> --agent A --export <file.csv>\n"
    '   or: csevals builtin-eval <project folder> --agent A --testset "name" --live [--published]'
)


def builtin_eval_command(words):
    """csevals builtin-eval. Exit code 0 when it worked, 2 for a mistake in what was asked, 3 or 4 else."""
    options, problem = read_options(words)
    if problem != "":
        masking.say(problem)
        print(USAGE)
        return exit_codes.CONFIG
    loaded, problems, summary = validate.load_and_check(options["folder"])
    for problem in problems:
        masking.say(problem)
    if loaded is None:
        return exit_codes.CONFIG
    if options["agent"] not in loaded["agents"]:
        masking.say("No agent " + options["agent"] + " in this project.")
        return exit_codes.CONFIG
    agent = loaded["agents"][options["agent"]]
    if options["export"] != "":
        Path(options["export"]).write_text(testset_text(agent), encoding="utf-8")
        where = "In Copilot Studio: the agent's Evaluation tab > New evaluation > upload it."
        masking.say("Wrote " + options["export"] + ". " + where)
        return exit_codes.PASSED
    return run_builtin(loaded, agent, options)


def read_options(words):
    """The folder and options of csevals builtin-eval. Gives back (the options, a problem or "")."""
    options = {"folder": "", "agent": "", "export": "", "testset": "", "live": False, "published": False}
    index = 0
    while index < len(words):
        word = words[index]
        # The option's name without its two dashes, like "agent" for --agent, is its key in options.
        if word in ["--agent", "--export", "--testset"]:
            if index + 1 == len(words):
                return options, word + " needs a value"
            options[word[2:]] = words[index + 1]
            index = index + 1
        elif word == "--live" or word == "--published":
            options[word[2:]] = True
        elif word.startswith("-"):
            return options, "Unknown option: " + word
        else:
            options["folder"] = word
        index = index + 1
    if options["folder"] == "" or options["agent"] == "":
        return options, "Give the project folder and --agent."
    if options["export"] == "" and options["testset"] == "":
        return options, "Give --export <file.csv>, or --testset with the test set's name."
    return options, ""


def testset_text(agent):
    """The CSV a test set is made from: the question and expected answer of each one-message case."""
    # The import takes only these two columns; the test methods are chosen in Copilot Studio.
    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_ALL, lineterminator="\n")
    writer.writerow(["question", "expectedResponse"])
    for case_file in agent["case_files"]:
        for row in case_file["rows"]:
            case = row["values"]
            one_message = text_in(case, "message") != "" and text_in(case, "journey") == ""
            if one_message and text_in(case, "enabled") != "no":
                writer.writerow([text_in(case, "message"), text_in(case, "expected_answer")])
    return output.getvalue()


def run_builtin(loaded, agent, options):
    """Run the test set in the built-in evaluation, then make a csevals run of its results."""
    # Like csevals run --live, this uses the real agent (and Copilot Studio's judges).
    if not options["live"] or os.environ.get("CSEVALS_LIVE") != "1":
        masking.say("csevals builtin-eval runs the real agent, so it needs --live and CSEVALS_LIVE=1.")
        return exit_codes.CONFIG
    if "builtin_eval" not in agent["settings"]:
        masking.say("agents/" + agent["name"] + "/agent.toml has no [builtin_eval] table.")
        return exit_codes.CONFIG
    settings.load_env_file(loaded["folder"])
    for name in variables.env_names(agent["settings"]["builtin_eval"]):
        if not os.environ.get(name):
            masking.say("The environment variable " + name + " is not set.")
            return exit_codes.SIGN_IN
    try:
        token = auth_user.get_token(builtin_eval.maker_of(agent), loaded["folder"], builtin_eval.SCOPE, True)
        testset_id = builtin_eval.find_testset(agent, token, options["testset"])
        masking.say("Running test set '" + options["testset"] + "' in Copilot Studio's evaluation...")
        run = builtin_eval.run_testset(agent, token, testset_id, options["published"])
        rows = builtin_eval.run_rows(run, builtin_eval.questions_of(agent, run))
    except ValueError as error:
        masking.say(str(error))
        return exit_codes.CONFIG
    except ClientAuthenticationError as error:
        masking.say("Dataverse: sign-in: " + str(error).splitlines()[0])
        return exit_codes.SIGN_IN
    except RuntimeError as error:
        masking.say(str(error))
        return exit_codes.problem_code(str(error))
    mode = "built-in evaluation run (" + str(run.get("state")) + ")"
    made, summary = builtin_run.make_run(loaded, rows, mode)
    cli_report.print_summary(made, summary)
    return exit_codes.PASSED
