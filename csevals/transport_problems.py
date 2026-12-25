"""What an HTTP status from an agent's service means, for both live transports (Agents SDK and Direct Line).

A problem is [kind, words]; the transports raise it as RuntimeError("kind: words"), so a journey reports it as
an error, not as the agent failing a step.
"""

# The kinds of problem: the ones an HTTP status gives (below), and timeout and connection.
KINDS = ["sign-in", "not found", "throttled", "service", "refused", "timeout", "connection"]


def kind_of(text):
    """The kind a problem's text starts with, like "timeout" in "timeout: the agent did not ...", or ""."""
    kind = text.split(":")[0]
    if kind in KINDS:
        return kind
    return ""


def problem_of_status(status):
    """The kind of problem an HTTP status means, and what to say about it."""
    code = " (" + str(status) + ")"
    if status == 401 or status == 403:
        return ["sign-in", "the agent refused the sign-in" + code + "; sign in again or check its access"]
    if status == 404 or status == 405:
        return ["not found", "no agent answers at this address" + code + "; check the agent's settings"]
    if status == 429:
        return ["throttled", "too many requests" + code]
    if status >= 500:
        return ["service", "the service failed" + code]
    return ["refused", "the service refused the request" + code]
