"""Keep each run's private folder (its whole chats and the judge's calls) only for project.toml [privacy]
keep_private_days days. The run's share folder, with its reports and results, and the history stay."""

import shutil
import time
from pathlib import Path

from csevals import masking
from csevals.validate import how_many


def remove_old_private_folders(project):
    """Delete the private folder of every run older than keep_private_days, and say how many went."""
    days = project["settings"].get("privacy", {}).get("keep_private_days")
    runs_folder = Path(project["folder"]) / "runs"
    if days is None or not runs_folder.is_dir():
        return
    # A run's id starts with the time it started, like 20261223-101500, so ids compare like times.
    oldest = time.strftime("%Y%m%d-%H%M%S", time.localtime(time.time() - days * 24 * 60 * 60))
    count = 0
    for run_folder in sorted(runs_folder.iterdir()):
        private = run_folder / "private"
        if run_folder.name < oldest and private.is_dir():
            shutil.rmtree(private)
            count = count + 1
    if count > 0:
        message = "Deleted the private folders of " + how_many(count, "run") + " older than " + str(days)
        masking.say(message + " days (project.toml [privacy] keep_private_days).")
