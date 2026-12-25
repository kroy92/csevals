"""csevals report: write a finished run's reports again, export a run in the built-in evaluation's CSV
columns, or make a run from a built-in evaluation export so that its results join the report and the trend.
"""

from pathlib import Path

from csevals import builtin_csv, builtin_import, builtin_run, masking, parity, report, results, validate

USAGE = (
    "Usage: csevals report <run folder> [--format builtin-csv]\n"
    "   or: csevals report <run folder> --compare <built-in evaluation run folder>\n"
    "   or: csevals report <project folder> --import <built-in export.csv>"
)


def report_command(words):
    """csevals report. Exit code 0 when the files were written, 2 for a mistake in what was asked."""
    options, problem = read_options(words)
    if problem != "":
        masking.say(problem)
        print(USAGE)
        return 2
    if options["import"] != "":
        return import_export(options["folder"], options["import"])

    folder = find_run_folder(options["folder"])
    if not (folder / "share" / "run.json").is_file():
        print("No finished run at " + options["folder"] + " (a run folder has share/run.json).")
        return 2
    run = results.run_at(folder)
    if options["compare"] != "":
        return write_parity(run, find_run_folder(options["compare"]))
    if options["format"] == "builtin-csv":
        write_builtin_csv(run)
        masking.say("Built-in evaluation CSV: runs/" + run["id"] + "/share/builtin.csv")
        return 0
    # The run folder is <project>/runs/<id>, and the project keeps the history the trend is read from.
    print_summary(run, report.write_reports(folder.parent.parent, run))
    return 0


def read_options(words):
    """The folder and the options of csevals report. Gives back (the options, a problem or "")."""
    options = {"folder": "", "format": "", "import": "", "compare": ""}
    index = 0
    while index < len(words):
        word = words[index]
        if word in ["--format", "--import", "--compare"]:
            if index + 1 == len(words):
                return options, word + " needs a value"
            # The option's name without its two dashes is its key in options.
            options[word[2:]] = words[index + 1]
            index = index + 1
        elif word.startswith("-"):
            return options, "Unknown option: " + word
        else:
            options["folder"] = word
        index = index + 1
    if options["folder"] == "":
        return options, "Which run (or, with --import, which project)? Give its folder."
    if options["format"] not in ["", "builtin-csv"]:
        return options, "--format can only be builtin-csv"
    return options, ""


def find_run_folder(text):
    """The run folder the user named. runs/latest means the newest run in that runs folder."""
    folder = Path(text).resolve()
    if folder.name != "latest" or not folder.parent.is_dir():
        return folder
    # Run folders are named by the time they started, so the newest has the last name.
    names = []
    for path in folder.parent.iterdir():
        if path.is_dir():
            names.append(path.name)
    if len(names) == 0:
        return folder
    return folder.parent / sorted(names)[-1]


def print_summary(run, summary):
    """Print the run's summary and where its reports are."""
    masking.say(summary.strip())
    masking.say("")
    masking.say("Reports: runs/" + run["id"] + "/share (summary.md, report.html, junit.xml)")


def write_parity(run, builtin_folder):
    """share/parity.md: this run's verdicts next to a built-in evaluation run's, for the same questions."""
    if not (builtin_folder / "share" / "run.json").is_file():
        print("No finished run at " + str(builtin_folder) + " (a run folder has share/run.json).")
        return 2
    builtin_run = results.run_at(builtin_folder)
    ours = parity.verdicts_of(results.read_results(run))
    theirs = parity.verdicts_of(results.read_results(builtin_run))
    text = parity.parity_text(run["id"], builtin_run["id"], ours, theirs)
    results.write_text(run["share"] / "parity.md", text)
    masking.say(text.strip())
    masking.say("")
    masking.say("Parity report: runs/" + run["id"] + "/share/parity.md")
    return 0


def write_builtin_csv(run):
    """share/builtin.csv: the run's results in the built-in evaluation's export columns."""
    run_results = results.read_results(run)
    rows = builtin_csv.export_rows(run_results, report.read_traces(run, run_results))
    results.write_text(run["share"] / "builtin.csv", builtin_csv.export_text(rows))


def import_export(project_text, file_text):
    """Make a run from a built-in evaluation export: its results, its reports and a row in the trend."""
    loaded, problems, summary = validate.load_and_check(project_text)
    for problem in problems:
        masking.say(problem)
    if loaded is None:
        return 2
    if not Path(file_text).is_file():
        print("No file at " + file_text)
        return 2
    try:
        rows = builtin_import.read_export(Path(file_text))
    except ValueError as error:
        masking.say(str(error))
        return 2
    run, summary = builtin_run.make_run(loaded, rows, "built-in evaluation import")
    print_summary(run, summary)
    return 0
