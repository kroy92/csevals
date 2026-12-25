"""csevals new (PLAN.md step E2): a new project for every sign-in method, which csevals check accepts."""

from csevals import cli, cli_new, project, variables
from csevals.validate_sign_in import METHOD_NEEDS


def test_a_new_project_passes_csevals_check(tmp_path, capsys):
    folder = tmp_path / "demo"
    assert cli.main(["new", str(folder), "--auth", "directline_secret"]) == 0
    assert cli.main(["check", str(folder)]) == 0
    assert "OK: 1 agent, 2 cases, 0 journeys, 1 metric, 0 side-effect checks" in capsys.readouterr().out
    agent = project.load_project(folder)["agents"]["agent"]
    assert agent["settings"]["connection"]["transport"] == "directline"
    assert agent["settings"]["auth"] == {"method": "directline_secret", "secret": "env:AGENT_SECRET"}


def test_every_sign_in_method_makes_a_project_that_checks(tmp_path, capsys):
    for method in METHOD_NEEDS:
        folder = tmp_path / method
        assert cli.main(["new", str(folder), "--auth", method]) == 0
        assert cli.main(["check", str(folder)]) == 0, capsys.readouterr().out
        auth = project.load_project(folder)["agents"]["agent"]["settings"]["auth"]
        for key in METHOD_NEEDS[method]:
            assert auth[key] == "env:AGENT_" + key.upper()


def test_env_example_lists_each_variable_once_and_no_values(tmp_path):
    folder = tmp_path / "demo"
    cli.main(["new", str(folder), "--auth", "app_certificate"])
    example = (folder / ".env.example").read_text(encoding="utf-8")
    names = []
    for line in example.splitlines():
        if not line.startswith("#"):
            assert line.endswith("=")  # a name, never a value
            names.append(line[:-1])
    loaded = project.load_project(folder)
    expected = []
    for name in variables.agent_variables(loaded["agents"]["agent"]) + ["JUDGE_FOUNDRY_URL"]:
        if name not in expected:
            expected.append(name)
    assert sorted(names) == sorted(expected)
    assert ".env" in (folder / ".gitignore").read_text(encoding="utf-8").splitlines()


def test_mistakes_are_refused_and_nothing_is_overwritten(tmp_path, capsys):
    folder = tmp_path / "used"
    folder.mkdir()
    (folder / "notes.txt").write_text("mine", encoding="utf-8")
    assert cli.main(["new", str(folder)]) == 2
    assert sorted(path.name for path in folder.iterdir()) == ["notes.txt"]
    assert cli.main(["new", str(tmp_path / "x"), "--auth", "password"]) == 2
    assert "Unknown sign-in method password. Known: user_device_code" in capsys.readouterr().out
    assert cli.main(["new"]) == 2


def test_the_template_ships_with_the_package():
    # pyproject.toml's package-data must list every template folder, or an installed csevals would lack them.
    folders = []
    for path in cli_new.TEMPLATE.rglob("*"):
        if path.is_file():
            folders.append(str(path.parent.relative_to(cli_new.TEMPLATE.parent.parent)).replace("\\", "/"))
    text = (cli_new.TEMPLATE.parent.parent.parent / "pyproject.toml").read_text(encoding="utf-8")
    for folder in folders:
        assert '"' + folder + '/*"' in text
