"""History: every case result in history/results.jsonl and one row per run in history/trend.csv."""

import csv
import json
from pathlib import Path

from csevals import masking

TREND_COLUMNS = ["run_id", "date", "project", "agents", "judge", "workers", "cases", "pass", "fail", "xfail"]
TREND_COLUMNS = TREND_COLUMNS + ["xpass", "flaky", "errors", "needs_review", "pass_rate", "judge_tokens"]
TREND_COLUMNS = TREND_COLUMNS + ["judge_cost", "estimated_credits", "minutes"]


def add_results(project_folder, results):
    """Add a run's results to history/results.jsonl, one masked line per case result."""
    path = Path(project_folder) / "history" / "results.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    # "a" adds to the end of the file, so earlier runs stay in it.
    with open(path, "a", encoding="utf-8") as file:
        for result in results:
            file.write(json.dumps(masking.mask_data(result), ensure_ascii=False) + "\n")
    return path


def add_trend_row(project_folder, row):
    """Add one run's row to history/trend.csv, with the column names first when the file is new."""
    path = Path(project_folder) / "history" / "trend.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    is_new = not path.is_file()
    with open(path, "a", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=TREND_COLUMNS)
        if is_new:
            writer.writeheader()
        writer.writerow(row)


def last_trend_rows(project_folder, count):
    """The last count rows of history/trend.csv, oldest first. None yet gives an empty list."""
    path = Path(project_folder) / "history" / "trend.csv"
    if not path.is_file():
        return []
    with open(path, encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    return rows[-count:]
