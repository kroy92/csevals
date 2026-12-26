"""Load a csevals project folder into plain dictionaries.

A project folder has project.toml and agents/<agent>/ folders. Each agent folder has agent.toml, rubrics.toml,
journeys/*.toml, cases/*.csv and maybe side_effects.toml. Loading only reads the files; validate.py checks
what is in them. A case is one row of a cases file, a dictionary from column name to text: text_in reads one
of its columns, and split_list one that holds a list, like "a; b; c".
"""

import csv
import tomllib
from pathlib import Path


def text_in(values, column):
    """The text in one column of a case. A short row gives None for missing columns, so that becomes ""."""
    value = values.get(column)
    if value is None:
        return ""
    return value.strip()


def split_list(text):
    """Turn "a; b;c" into ["a", "b", "c"]. Empty text gives an empty list."""
    items = []
    for part in text.split(";"):
        if part.strip() != "":
            items.append(part.strip())
    return items


def listed(items):
    """The opposite of split_list: ["a", "b"] becomes "a; b". An empty list becomes "none"."""
    if len(items) == 0:
        return "none"
    return "; ".join(items)


def read_toml(path):
    """Read a TOML file into a dictionary. A missing or broken file gives a message that names the file."""
    if not path.is_file():
        raise ValueError(str(path) + ": file not found")
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        raise ValueError(str(path) + ": not valid TOML: " + str(error)) from error


def read_cases_file(path):
    """Read one cases CSV file: its column names and its rows (each row remembers its line number)."""
    # utf-8-sig also reads files saved by Excel, which start with an invisible "byte order mark".
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        rows = []
        for values in reader:
            rows.append({"line": reader.line_num, "values": values})
        columns = reader.fieldnames
    if columns is None:
        columns = []
    return {"file": path.name, "columns": columns, "rows": rows}


def load_agent(folder):
    """Load one agent folder: its settings, rubrics, journeys (by name) and case files."""
    agent = {"name": folder.name, "folder": folder}
    agent["settings"] = read_toml(folder / "agent.toml")
    agent["rubrics"] = read_toml(folder / "rubrics.toml")
    # side_effects.toml is optional: only agents whose chats save something in Dataverse have one.
    agent["side_effects"] = None
    if (folder / "side_effects.toml").is_file():
        agent["side_effects"] = read_toml(folder / "side_effects.toml")

    agent["journeys"] = {}
    for path in sorted((folder / "journeys").glob("*.toml")):
        agent["journeys"][path.stem] = read_toml(path)

    agent["case_files"] = []
    for path in sorted((folder / "cases").glob("*.csv")):
        agent["case_files"].append(read_cases_file(path))
    return agent


def load_project(folder):
    """Load project.toml and every agent it lists."""
    folder = Path(folder)
    project = {"folder": folder, "settings": read_toml(folder / "project.toml"), "agents": {}}

    agent_names = project["settings"].get("agents", [])
    if not isinstance(agent_names, list):
        message = str(folder / "project.toml") + ": 'agents' must be a list"
        raise ValueError(message + ', for example agents = ["quiz"]')

    for name in agent_names:
        agent_folder = folder / "agents" / str(name)
        if not agent_folder.is_dir():
            raise ValueError(str(agent_folder) + ": folder not found (it is listed in project.toml)")
        project["agents"][name] = load_agent(agent_folder)
    return project
