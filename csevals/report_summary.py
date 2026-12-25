"""The run summary (summary.md, also printed after a run): what ran, the counts, what failed and why,
what needs review, and the trend. "As expected" counts the cases that passed and the known defects that
failed (xfail).
"""

from csevals.results import case_name

NO_JUDGE = "None (plain check, no AI judge)"


def counts_of(run_results):
    """How many results ended each way, how many are flaky or need review, and the judge tokens used."""
    counts = {"cases": 0, "pass": 0, "fail": 0, "error": 0, "xfail": 0, "xpass": 0, "flaky": 0, "review": 0}
    counts["tokens"] = 0
    for result in run_results:
        counts["cases"] = counts["cases"] + 1
        counts[result["status"]] = counts[result["status"]] + 1
        if result.get("flaky"):
            counts["flaky"] = counts["flaky"] + 1
        if result["needs_review"]:
            counts["review"] = counts["review"] + 1
        counts["tokens"] = counts["tokens"] + result.get("judge_tokens", 0)
    return counts


def judges_of(run_results):
    """The judges that scored the run, like "gpt-6.2-sol (reasoning: max)", or "no judge"."""
    names = []
    for result in run_results:
        for metric in result["metrics"]:
            judge = metric.get("judge", "")
            if judge != "" and judge != NO_JUDGE and judge not in names:
                names.append(judge)
    if len(names) == 0:
        return "no judge"
    return "; ".join(names)


def header_line(manifest, run_results):
    """What ran: the project, the agents, the mode, the judge, how many cases and how long it took."""
    line = "Project " + str(manifest["project"]) + " · agents " + ", ".join(manifest["agents"])
    line = line + " · " + manifest["mode"] + " · judge " + judges_of(run_results)
    return line + " · " + str(len(run_results)) + " cases · " + str(manifest["minutes"]) + " min"


def counts_line(run_results):
    """How the cases ended, like: PASS 1 · FAIL 2 · ERROR 0 · KNOWN DEFECT 0 · ..."""
    counts = counts_of(run_results)
    line = "PASS " + str(counts["pass"]) + " · FAIL " + str(counts["fail"])
    line = line + " · ERROR " + str(counts["error"]) + " · KNOWN DEFECT " + str(counts["xfail"])
    line = line + " · KNOWN DEFECT PASSED " + str(counts["xpass"]) + " · FLAKY " + str(counts["flaky"])
    line = line + " · NEEDS REVIEW " + str(counts["review"])
    return line + " · judge tokens " + str(counts["tokens"])


def summary_text(manifest, run_results, trend_rows):
    """The whole summary, in plain Markdown."""
    lines = ["# EVALS " + manifest["run_id"], "", header_line(manifest, run_results), ""]
    lines = lines + [counts_line(run_results), "", "## What failed and why", ""]
    lines = lines + or_nothing(failure_lines(run_results), "Nothing failed.")
    lines = lines + ["", "## Needs review (a judge score below 1.0)", ""]
    lines = lines + or_nothing(review_lines(run_results), "Nothing needs review.")
    lines = lines + ["", "## Trend of the last runs, oldest first (as expected / cases)", ""]
    lines.append(trend_text(trend_rows))
    return "\n".join(lines) + "\n"


def or_nothing(lines, nothing):
    """The lines, or one line saying there are none."""
    if len(lines) == 0:
        return [nothing]
    return lines


def failure_lines(run_results):
    """Each case that did not end as expected: its first reason, its likely defects and its trace."""
    lines = []
    for result in run_results:
        if result["status"] == "pass" or result["status"] == "xfail":
            continue
        reason = one_line(result["reason"], 300)
        if result["status"] == "xpass":
            reason = "the known defect did not show, so it may be fixed: " + result["known_defect"]
        name = case_name(result["agent"], result["case_id"], result["repeat"])
        line = "- " + name + " (" + result["status"] + "): " + reason
        lines.append(line + " [trace: " + result["trace"] + "]")
        for metric in result["metrics"]:
            if metric["triage"].startswith("likely defect"):
                lines.append("  - " + metric_text(metric) + ': "' + excerpt(metric) + '"')
    return lines


def review_lines(run_results):
    """Each case with a judge score below 1.0, and those scores."""
    lines = []
    for result in run_results:
        scores = []
        for metric in result["metrics"]:
            if metric["triage"] != "":
                scores.append(metric_text(metric))
        if len(scores) > 0:
            name = case_name(result["agent"], result["case_id"], result["repeat"])
            lines.append("- " + name + ": " + " · ".join(scores))
    return lines


def metric_text(metric):
    """A metric's short name and score, like "Role Adherence 0.97 (likely defect: 'should have')"."""
    text = metric["name"].replace(" [Conversational GEval]", "") + " " + str(round(metric["score"], 2))
    if metric["triage"].startswith("likely defect"):
        text = text + " (" + metric["triage"] + ")"
    return text


def excerpt(metric):
    """The part of the judge's reason around the critical phrase that made it a likely defect."""
    # The triage looks like: likely defect: 'even though'. The phrase is between the first ' and the last '.
    phrase = metric["triage"][len("likely defect: '") : -1]
    reason = one_line(metric["reason"], 100000)
    where = reason.lower().find(phrase.lower())
    if where == -1:
        return one_line(reason, 200)
    start = max(0, where - 100)
    end = min(len(reason), where + len(phrase) + 100)
    return "..." + reason[start:end] + "..."


def one_line(text, size):
    """Text on one line, cut to size characters ("..." shows where it was cut)."""
    text = " ".join(str(text).split())
    if len(text) > size:
        return text[:size] + "..."
    return text


def trend_text(trend_rows):
    """The trend on one line, oldest run first, like "3/3 · 2/3 · 1/3"."""
    parts = []
    for row in trend_rows:
        parts.append(str(int(row["pass"]) + int(row["xfail"])) + "/" + row["cases"])
    if len(parts) == 0:
        return "No runs yet."
    return " · ".join(parts)
