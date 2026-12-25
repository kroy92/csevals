"""JUnit XML for the Azure Pipelines Tests tab: one test per case and repeat, with its scores as properties.

pass shows as passed, fail and xpass as failed, error as an error, and xfail (a known defect) as skipped.
"""

import xml.etree.ElementTree as ElementTree

from csevals import masking


def junit_xml(run_id, run_results):
    """The run's results as JUnit XML text, masked. ElementTree escapes the special characters."""
    suites = ElementTree.Element("testsuites", {"name": "csevals " + run_id})
    suite_of = {}
    for result in run_results:
        if result["agent"] not in suite_of:
            suite_of[result["agent"]] = ElementTree.SubElement(suites, "testsuite", {"name": result["agent"]})
        seconds = result["timing"]["chat_s"] + result["timing"]["judge_s"]
        name = result["case_id"] + "-r" + str(result["repeat"])
        attributes = {"classname": result["agent"], "name": name, "time": str(round(seconds, 1))}
        test = ElementTree.SubElement(suite_of[result["agent"]], "testcase", attributes)
        add_properties(test, result)
        add_outcome(test, result)
    count_tests(suites)
    for suite in suites:
        count_tests(suite)
    return ElementTree.tostring(suites, encoding="unicode")


def add_properties(test, result):
    """Properties the Tests tab shows for a test: its status, its triage, its scores and its trace."""
    found = ElementTree.SubElement(test, "properties")
    values = [["status", result["status"]], ["needs_review", result["needs_review"]]]
    values = values + [["likely_defect", result["likely_defect"]], ["severity", result["severity"]]]
    values = values + [["flaky", result.get("flaky", False)], ["transport", result["transport"]]]
    values = values + [["trace", result["trace"]]]
    for metric in result["metrics"]:
        score = metric["score"]
        if metric.get("invalid"):
            score = "invalid"
        values.append(["score: " + metric["name"], score])
    for name, value in values:
        ElementTree.SubElement(found, "property", {"name": name, "value": masking.mask_text(str(value))})


def add_outcome(test, result):
    """A failure, an error or a skip under the test, by the case's status. A passed test has none."""
    reason = masking.mask_text(result["reason"])
    known = masking.mask_text(result["known_defect"])
    # The Tests tab shows the message in its list, so it is kept short; the full reason is the element's text.
    attributes = {"message": reason[:300], "type": result["exit_reason"]}
    if result["status"] == "fail":
        failure = ElementTree.SubElement(test, "failure", attributes)
        failure.text = reason
    elif result["status"] == "xpass":
        message = "The known defect did not show, so it may be fixed: " + known
        ElementTree.SubElement(test, "failure", {"message": message, "type": "xpass"})
    elif result["status"] == "error":
        error = ElementTree.SubElement(test, "error", attributes)
        error.text = reason
    elif result["status"] == "xfail":
        ElementTree.SubElement(test, "skipped", {"message": "known defect: " + known})


def count_tests(element):
    """Write the numbers of tests, failures, errors and skips on a testsuites or testsuite element."""
    counts = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for test in element.iter("testcase"):
        counts["tests"] = counts["tests"] + 1
        if test.find("failure") is not None:
            counts["failures"] = counts["failures"] + 1
        if test.find("error") is not None:
            counts["errors"] = counts["errors"] + 1
        if test.find("skipped") is not None:
            counts["skipped"] = counts["skipped"] + 1
    for name in counts:
        element.set(name, str(counts[name]))
