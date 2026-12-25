"""A run's private folder is kept only for project.toml [privacy] keep_private_days days (retention.py)."""

import time

from run_helpers import copy_example, keep_environment

from csevals import cli, project, validate


def earlier_run(folder, days_ago):
    """Make a run that started days_ago days ago, with a file in its share and its private folder."""
    run_id = time.strftime("%Y%m%d-%H%M%S", time.localtime(time.time() - days_ago * 24 * 60 * 60)) + "-quiz"
    for part in ["share", "private"]:
        (folder / "runs" / run_id / part).mkdir(parents=True)
        (folder / "runs" / run_id / part / "made-up.json").write_text("{}", encoding="utf-8")
    return folder / "runs" / run_id


def test_a_run_deletes_private_folders_older_than_keep_private_days(tmp_path, monkeypatch, capsys):
    keep_environment(monkeypatch)
    folder = copy_example(tmp_path)  # its project.toml keeps them for 30 days
    old = earlier_run(folder, 31)
    recent = earlier_run(folder, 29)
    cli.main(["run", str(folder), "--case", "S1"])

    assert not (old / "private").exists()
    assert (old / "share" / "made-up.json").is_file()  # its reports and results stay
    assert (recent / "private" / "made-up.json").is_file()
    printed = capsys.readouterr().out
    assert "Deleted the private folders of 1 run older than 30 days (project.toml [privacy]" in printed
    # The new run's own private folder is there.
    newest = sorted((folder / "runs").iterdir())[-1]
    assert (newest / "private" / "chats").is_dir()


def test_keep_private_days_is_a_whole_number(tmp_path):
    folder = copy_example(tmp_path)
    loaded = project.load_project(folder)
    loaded["settings"]["privacy"]["keep_private_days"] = "30"
    problems, summary = validate.check_project(loaded)
    assert problems == ["project.toml [privacy] keep_private_days: needs a whole number of days, 0 or more"]
