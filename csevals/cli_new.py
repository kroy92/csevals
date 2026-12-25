"""csevals new <folder> [--auth METHOD]: make a new project from the template, ready to edit (PLAN.md E2).

The template (templates/project) has a project.toml, one agent with a rubric and two cases. The agent's
[connection] and [auth] tables are written for the chosen sign-in method, using the settings that method needs
(validate_sign_in.METHOD_NEEDS), each as env:NAME. .env.example lists every variable to fill in.
"""

import re
import shutil
from pathlib import Path

from csevals import exit_codes, masking
from csevals.validate_sign_in import METHOD_NEEDS

TEMPLATE = Path(__file__).resolve().parent / "templates" / "project"
USAGE = "Usage: csevals new <new project folder> [--auth METHOD]"
DIRECT_LINE = ["directline_token_endpoint", "directline_secret"]


def new_command(words):
    """csevals new. Exit code 0 when the project was made, 2 for a mistake in what was asked."""
    folder, method, problem = read_options(words)
    if problem != "":
        masking.say(problem)
        print(USAGE)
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


def read_options(words):
    """The new folder and the sign-in method. Gives back (folder, method, a problem or "")."""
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
    if method not in METHOD_NEEDS:
        known = ", ".join(METHOD_NEEDS)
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
    for key in METHOD_NEEDS[method]:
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
