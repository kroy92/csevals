"""The run's [limits] from project.toml (PLAN.md step D8).

- max_parallel_chats: csevals run uses at most this many workers (-n).
- max_messages_per_minute: all workers together send at most this many messages a minute. Agents in trial and
  developer environments allow about 10 generative requests a minute and answer more with throttling errors,
  so each worker waits long enough between two of its own messages.
- max_write_cases_per_run: a live run makes at most this many chats that write data (each repeat counts).
"""

import os
import time

from csevals.validate_cases import text_in

# This worker's pacing: the least time between two of its messages, and when it sent the last one.
PACE = {"gap_s": 0, "last_sent": None}


def worker_count():
    """How many test workers share the run. pytest -n sets PYTEST_XDIST_WORKER_COUNT; without -n it is 1."""
    return int(os.environ.get("PYTEST_XDIST_WORKER_COUNT", "1"))


def start_pacing(limits):
    """Set this worker's gap between messages: its share of max_messages_per_minute (no limit, no gap)."""
    PACE["gap_s"] = 0
    PACE["last_sent"] = None
    per_minute = limits.get("max_messages_per_minute")
    if per_minute:
        PACE["gap_s"] = 60 * worker_count() / per_minute


def pace():
    """Before a message: wait until the gap since this worker's last message is over, then note the time."""
    if PACE["last_sent"] is not None:
        wait_s = PACE["gap_s"] - (time.monotonic() - PACE["last_sent"])
        if wait_s > 0:
            time.sleep(wait_s)
    PACE["last_sent"] = time.monotonic()


def workers_allowed(limits, workers):
    """The -n value a run uses: the one asked for, but never more than max_parallel_chats."""
    most = limits.get("max_parallel_chats")
    if workers == "" or not most:
        return workers
    if workers.isdigit() and int(workers) <= most:
        return workers
    # More than allowed, or "auto".
    return str(most)


def write_cases_problem(loaded, chosen):
    """A problem when more chosen chats write data than max_write_cases_per_run allows, else ""."""
    most = loaded["settings"].get("limits", {}).get("max_write_cases_per_run")
    if most is None:
        return ""
    count = 0
    for item in chosen:
        if writes(loaded["agents"][item["agent"]], item["case"]):
            count = count + 1
    if count <= most:
        return ""
    found = str(count) + " chats that write data"
    return "These choices make " + found + ", more than [limits] max_write_cases_per_run = " + str(most) + "."


def writes(agent, case):
    """True when a case writes data: its writes column says yes, or its journey says what it writes."""
    if text_in(case, "writes") == "yes":
        return True
    name = text_in(case, "journey")
    if name == "" and text_in(case, "message") == "":
        name = agent["settings"].get("defaults", {}).get("journey", "")
    return name in agent["journeys"] and "writes" in agent["journeys"][name]
