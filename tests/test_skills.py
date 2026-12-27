"""The five skills for AI coding assistants. Claude Code reads .claude/skills, Codex reads .agents/skills, and
GitHub Copilot reads both, so the two folders must hold the same files."""

from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent
# In the order a team uses them.
SKILLS = [
    "setup-agent-tests",
    "explore-agent",
    "write-agent-tests",
    "run-agent-tests",
    "automate-agent-tests",
]


def skill_text(where, name):
    """The SKILL.md of one skill, in .claude or .agents."""
    return (FOLDER / where / "skills" / name / "SKILL.md").read_text(encoding="utf-8")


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


def test_both_folders_hold_the_same_skills():
    for where in [".claude", ".agents"]:
        names = []
        for path in sorted((FOLDER / where / "skills").iterdir()):
            names.append(path.name)
        assert names == sorted(SKILLS)
    for name in SKILLS:
        assert skill_text(".claude", name) == skill_text(".agents", name)


def test_each_skill_has_its_name_and_a_description():
    for name in SKILLS:
        fields = front_matter(skill_text(".claude", name))
        assert fields["name"] == name
        # The tools pick a skill by its description; the Agent Skills format allows 1,024 characters.
        assert 0 < len(fields["description"]) <= 1024


def test_each_skill_hands_over_to_real_skills():
    # Each skill ends by naming the next skills in bold. A misspelt name would send the assistant nowhere.
    for name in SKILLS:
        ending = skill_text(".claude", name).split("## When you finish")[1]
        parts = ending.split("**")
        assert len(parts) > 1
        for index in range(1, len(parts), 2):
            assert parts[index] in SKILLS
