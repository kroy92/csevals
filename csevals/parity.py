"""The parity report: the same questions judged by csevals and by Copilot Studio's built-in evaluation,
method by method (PLAN.md D9). csevals' checks and metrics that are the same methods carry the built-in names
(builtin_csv.BUILTIN_NAMES), so for each method the two verdicts can be put side by side, question by
question. Only Pass and Fail are verdicts: an Error or Invalid is a problem with the test, not a judgment.
"""

from csevals import builtin_csv

VERDICTS = ["Pass", "Fail"]


def verdicts_of(run_results):
    """Each question's methods and their results: {question: {method: [result, reason]}}."""
    found = {}
    for result in run_results:
        # A case run more than once is compared by its first repeat.
        if result.get("repeat", 1) != 1:
            continue
        methods = {}
        # Each method is [type, result, passing score, reason]; the passing score isn't compared.
        for method in builtin_csv.methods_of(result):
            methods[method[0]] = [method[1], method[3]]
        found[result.get("question", "").strip()] = methods
    return found


def compare(ours, theirs):
    """For each method both runs used on a question: how often the verdicts agree, and where they don't."""
    methods = {}
    for question in theirs:
        if question not in ours:
            continue
        for method in theirs[question]:
            if method not in ours[question]:
                continue
            mine = ours[question][method]
            builtin = theirs[question][method]
            if method not in methods:
                methods[method] = {"compared": 0, "agree": 0, "different": []}
            if mine[0] not in VERDICTS or builtin[0] not in VERDICTS:
                continue
            methods[method]["compared"] = methods[method]["compared"] + 1
            if mine[0] == builtin[0]:
                methods[method]["agree"] = methods[method]["agree"] + 1
            else:
                methods[method]["different"].append([question, mine, builtin])
    return methods


def parity_text(our_run_id, builtin_run_id, ours, theirs):
    """The parity report as Markdown: a table of agreement per method, then every disagreement."""
    matched = 0
    for question in theirs:
        if question in ours:
            matched = matched + 1
    text = "# Parity: csevals and Copilot Studio's built-in evaluation\n\n"
    text = text + "csevals run " + our_run_id + " and built-in evaluation run " + builtin_run_id + ". "
    text = text + str(matched) + " of the built-in run's " + str(len(theirs)) + " questions are in both.\n\n"
    text = text + "| Method | Judged by both | Same verdict | Different |\n|---|---|---|---|\n"
    methods = compare(ours, theirs)
    for method in methods:
        counts = methods[method]
        text = text + "| " + method + " | " + str(counts["compared"]) + " | " + str(counts["agree"])
        text = text + " | " + str(len(counts["different"])) + " |\n"
    if len(methods) == 0:
        text = text + "| (no method was used by both runs) | 0 | 0 | 0 |\n"
    text = text + "\n## Different verdicts\n\n"
    found = False
    for method in methods:
        for question, mine, builtin in methods[method]["different"]:
            found = True
            text = text + "- " + method + ', "' + question + '": '
            text = text + "csevals " + mine[0] + " (" + mine[1] + "); "
            text = text + "built-in " + builtin[0] + " (" + builtin[1] + ")\n"
    if not found:
        text = text + "None.\n"
    return text
