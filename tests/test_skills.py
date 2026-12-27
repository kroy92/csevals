"""The skills for AI coding assistants. They ship inside csevals (csevals/templates/skills), and
csevals skills <folder> writes them where Claude Code (.claude/skills), and Codex and GitHub Copilot
(.agents/skills), read them. This repository keeps those two copies too, made with csevals skills ."""

from pathlib import Path

from csevals import cli

FOLDER = Path(__file__).resolve().parent.parent
# In the order a team uses them.
SKILLS = [
    "setup-agent-tests",
    "explore-agent",
    "write-agent-tests",
    "run-agent-tests",
    "automate-agent-tests",
]


def skill_names(skills_folder):
    """The names of the skill folders in a skills folder, in alphabetical order."""
    names = []
    for path in sorted(skills_folder.iterdir()):
        names.append(path.name)
    return names


def skill_text(skills_folder, name):
    """The SKILL.md of one skill."""
    return (skills_folder / name / "SKILL.md").read_text(encoding="utf-8")


def front_matter(text):
    """The lines between the two --- lines at the top of a SKILL.md, as {key: value}."""
    lines = text.splitlines()
    assert lines[0] == "---"
    fields = {}
    for line in lines[1:]:
        if line == "---":
            return fields
        key, value = line.split(": ", 1)
        fields[key] = value
    raise AssertionError("The front matter has no closing ---")


def test_the_package_holds_the_skills():
    assert skill_names(cli.SKILLS_TEMPLATE) == sorted(SKILLS)
    # pyproject.toml's package-data must list them, or an installed csevals would lack them.
    assert '"templates/skills/*/*"' in (FOLDER / "pyproject.toml").read_text(encoding="utf-8")


def test_each_skill_has_its_name_and_a_description():
    for name in SKILLS:
        fields = front_matter(skill_text(cli.SKILLS_TEMPLATE, name))
        assert fields["name"] == name
        # The tools pick a skill by its description; the Agent Skills format allows 1,024 characters.
        assert 0 < len(fields["description"]) <= 1024


def test_each_skill_hands_over_to_real_skills():
    # Each skill ends by naming the next skills in bold. A misspelt name would send the assistant nowhere.
    for name in SKILLS:
        ending = skill_text(cli.SKILLS_TEMPLATE, name).split("## When you finish")[1]
        parts = ending.split("**")
        assert len(parts) > 1
        for index in range(1, len(parts), 2):
            assert parts[index] in SKILLS


def test_csevals_skills_writes_them_for_every_tool(tmp_path, capsys):
    folder = tmp_path / "agent-tests"
    assert cli.main(["skills", str(folder)]) == 0
    assert "/setup-agent-tests" in capsys.readouterr().out
    for tool_folder in [".claude", ".agents"]:
        for name in SKILLS:
            assert skill_text(folder / tool_folder / "skills", name) == skill_text(cli.SKILLS_TEMPLATE, name)
    # Again, like after an upgrade: the skills are simply written over.
    assert cli.main(["skills", str(folder)]) == 0


def test_csevals_skills_needs_one_folder(capsys):
    assert cli.main(["skills"]) == 2
    assert "Usage: csevals skills <folder>" in capsys.readouterr().out


def test_this_repository_has_the_same_skills():
    # After changing a skill in csevals/templates/skills, "csevals skills ." updates these copies.
    for tool_folder in [".claude", ".agents"]:
        skills_folder = FOLDER / tool_folder / "skills"
        assert skill_names(skills_folder) == sorted(SKILLS)
        for name in SKILLS:
            assert skill_text(skills_folder, name) == skill_text(cli.SKILLS_TEMPLATE, name)
