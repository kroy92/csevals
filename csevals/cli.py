"""The csevals command: show the version, make, check, run, record or report on a project, or test the
framework.

csevals new <folder> [--auth METHOD] makes a new project from the template (templates/project): a
project.toml, one agent with a rubric and two cases. The agent's [connection] and [auth] tables are written
for the chosen sign-in method, using the settings that method needs (validate_agent.AUTH_METHODS), each as
env:NAME. .env.example lists every variable to fill in. csevals signin signs in once as each agent's test user
and saves the sign-in for later runs (auth_user.py). csevals skills <folder> writes the skills for AI coding
assistants (templates/skills) into a folder.
"""

import re
import shutil
import sys
from pathlib import Path

import csevals
from csevals import (
    auth_user,
    builtin_eval,
    cli_record,
    cli_report,
    cli_run,
    doctor,
    exit_codes,
    masking,
    preflight,
    settings,
    transport_sdk,
    validate,
)
from csevals.validate_agent import AUTH_METHODS

# The folder with pyproject.toml, pytest.ini and the tests.
FRAMEWORK_FOLDER = Path(__file__).resolve().parent.parent
TEMPLATE = Path(__file__).resolve().parent / "templates" / "project"
SKILLS_TEMPLATE = Path(__file__).resolve().parent / "templates" / "skills"
DIRECT_LINE = ["directline_token_endpoint", "directline_secret"]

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
  csevals skills <folder>      write the skills for Claude Code, Codex and GitHub Copilot into a folder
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
        "new": new_command,
        "check": run_check,
        "run": cli_run.run_command,
        "report": cli_report.report_command,
        "builtin-eval": builtin_eval.builtin_eval_command,
        "record": cli_record.record_command,
        "signin": run_signin,
        "doctor": doctor.doctor_command,
        "skills": skills_command,
        "selftest": run_selftest,
    }
    if command in commands:
        return commands[command](words[1:])

    print("Unknown command: " + command)
    print(HELP_TEXT)
    return 2


def new_command(words):
    """csevals new. Exit code 0 when the project was made, 2 for a mistake in what was asked."""
    folder, method, problem = new_options(words)
    if problem != "":
        masking.say(problem)
        print("Usage: csevals new <new project folder> [--auth METHOD]")
        return exit_codes.CONFIG
    if folder.exists() and any(folder.iterdir()):
        masking.say("The folder " + str(folder) + " is not empty, so nothing was written.")
        return exit_codes.CONFIG

    shutil.copytree(TEMPLATE, folder, dirs_exist_ok=True)
    agent_file = folder / "agents" / "agent" / "agent.toml"
    agent_text = agent_file.read_text(encoding="utf-8")
    agent_text = agent_text.replace("{connection_and_auth}", connection_and_auth(method))
    agent_file.write_text(agent_text, encoding="utf-8")
    project_text = (folder / "project.toml").read_text(encoding="utf-8")
    (folder / ".env.example").write_text(env_example(project_text + agent_text), encoding="utf-8")
    (folder / ".gitignore").write_text(".env\nruns/\nhistory/\n", encoding="utf-8")
    masking.say("Made a csevals project in " + str(folder) + " (the agent signs in with " + method + ").")
    masking.say("Next: copy .env.example to .env and fill it in, and write your cases in")
    masking.say("agents/agent/cases/cases.csv. Then run: csevals check " + str(folder))
    return exit_codes.PASSED


def skills_command(words):
    """csevals skills <folder>: write the skills for AI coding assistants into a folder. Run it again after
    an upgrade: the skills are written over with the installed version's."""
    if len(words) != 1:
        print("Usage: csevals skills <folder>")
        return exit_codes.CONFIG
    folder = Path(words[0])
    # Claude Code reads .claude/skills; Codex and GitHub Copilot read .agents/skills.
    for tool_folder in [".claude", ".agents"]:
        shutil.copytree(SKILLS_TEMPLATE, folder / tool_folder / "skills", dirs_exist_ok=True)
    masking.say("Wrote the skills to " + str(folder / ".claude" / "skills") + " (Claude Code) and")
    masking.say(str(folder / ".agents" / "skills") + " (Codex and GitHub Copilot).")
    masking.say("Next: open " + str(folder.resolve()) + " in one of them and type /setup-agent-tests.")
    return exit_codes.PASSED


def new_options(words):
    """csevals new's folder and sign-in method. Gives back (folder, method, a problem or "")."""
    folder = None
    method = "directline_token_endpoint"
    index = 0
    while index < len(words):
        if words[index] == "--auth" and index + 1 < len(words):
            method = words[index + 1]
            index = index + 1
        elif words[index].startswith("-"):
            return folder, method, "Unknown option: " + words[index]
        else:
            folder = Path(words[index])
        index = index + 1
    if folder is None:
        return folder, method, "Where should the new project go? Give a folder."
    if method not in AUTH_METHODS:
        known = ", ".join(AUTH_METHODS)
        return folder, method, "Unknown sign-in method " + method + ". Known: " + known + "."
    return folder, method, ""


def connection_and_auth(method):
    """agent.toml's [connection] and [auth] tables for a sign-in method, with env: names to fill in."""
    lines = ["[connection]"]
    if method in DIRECT_LINE:
        lines.append('transport = "directline"')
        if method == "directline_token_endpoint":
            lines.append('token_endpoint = "env:AGENT_TOKEN_ENDPOINT"   # Channels > Native app')
            # The agent's Direct Line region is looked up through its token endpoint.
            lines.append('region = "auto"')
    elif method.startswith("app_"):
        lines.append('transport = "agents_sdk"')
        lines.append('connection_url = "env:AGENT_CONNECTION_URL"   # Channels > App (Agents SDK)')
    else:
        lines.append('transport = "agents_sdk"')
        lines.append('environment_id = "env:AGENT_ENVIRONMENT_ID"   # Settings > Advanced > Metadata')
        lines.append('schema_name = "env:AGENT_SCHEMA_NAME"')
    lines.append("")
    lines.append("[auth]")
    lines.append('method = "' + method + '"')
    for key in AUTH_METHODS[method]["needs"]:
        lines.append(key + ' = "env:AGENT_' + key.upper() + '"')
    return "\n".join(lines)


def env_example(text):
    """.env.example: every env:NAME the project's files use, once each, with no values."""
    lines = ["# Copy this file to .env in this folder and fill in each value. Never commit .env."]
    # Only values like key = "env:NAME"; the comments mention env:NAME too.
    for name in re.findall(r'= "env:([A-Z0-9_]+)"', text):
        if name + "=" not in lines:
            lines.append(name + "=")
    return "\n".join(lines) + "\n"


def run_signin(words):
    """csevals signin <folder> [--agent A]: sign in once as each agent's test user, and save the sign-in."""
    if len(words) == 0 or (len(words) > 1 and (len(words) != 3 or words[1] != "--agent")):
        print("Usage: csevals signin <project folder> [--agent name]")
        return exit_codes.CONFIG
    loaded, problems, summary = validate.load_and_check(words[0])
    for problem in problems:
        masking.say(problem)
    if loaded is None:
        return exit_codes.CONFIG
    # On a laptop the env: values come from the project's .env file; a pipeline's own variables win.
    settings.load_env_file(loaded["folder"])
    chosen = list(loaded["agents"])
    if len(words) == 3:
        if words[2] not in loaded["agents"]:
            masking.say("No agent " + words[2] + " in this project.")
            return exit_codes.CONFIG
        chosen = [words[2]]

    for name in chosen:
        agent = loaded["agents"][name]
        scopes = user_scopes(agent)
        if len(scopes) == 0:
            method = agent["settings"]["auth"]["method"]
            masking.say("Agent " + name + " signs in with " + method + ": there is no user sign-in to save.")
            continue
        try:
            # Each scope is its own sign-in (another app), so an entry may show two device codes.
            for scope in scopes:
                auth_user.get_token(agent, loaded["folder"], scope, True)
        except RuntimeError as error:
            masking.say(str(error))
            return exit_codes.SIGN_IN
        masking.say("Signed in for agent " + name + ". csevals run will use this saved sign-in.")
    return exit_codes.PASSED


def user_scopes(agent):
    """What csevals signin signs the test user in for: the agent, and with SSO its Token exchange URL."""
    auth = agent["settings"]["auth"]
    scopes = []
    if auth["method"].startswith("user_"):
        scopes.append(transport_sdk.token_scope(agent["settings"]["connection"]))
    if auth.get("sign_in") == "sso":
        scopes.append(settings.get_value(auth["sso_scope"]))
    return scopes
