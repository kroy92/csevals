"""Every csevals command in the docs works (PLAN.md step E1). The commands in each page's powershell blocks
are run in order, on copies of the examples, with fakes for every sign-in and service, so nothing is called.

Not run: csevals selftest (it is this test run), and commands with a <placeholder> for the reader to fill in.
A live command is run too: without CSEVALS_LIVE=1 it must be refused, which shows that it is written right.
"""

import shlex
from pathlib import Path

from directline_fakes import SECRET, TOKEN_ENDPOINT, fake_service
from judge_fakes import fake_judge_service
from quiz_fakes import set_quiz_values
from run_helpers import copy_example, keep_environment
from sign_in_fakes import TEST_USER, fake_azure_sign_in, fake_msal, signed_in_as

from csevals import cli

FOLDER = Path(__file__).resolve().parent.parent
START = ".\\.venv\\Scripts\\csevals "
# What a live run or recording says when CSEVALS_LIVE=1 is not set.
REFUSED = "CSEVALS_LIVE=1"


def doc_pages():
    """README.md and every page in docs."""
    return [FOLDER / "README.md"] + sorted((FOLDER / "docs").rglob("*.md"))


def commands_in(page):
    """The csevals commands in a page's powershell blocks, each as its words after "csevals"."""
    commands = []
    in_block = False
    for line in page.read_text(encoding="utf-8").splitlines():
        if line.startswith("```powershell"):
            in_block = True
        elif line.startswith("```"):
            in_block = False
        elif in_block and line.startswith(START) and "<" not in line:
            words = []
            # posix=False keeps the backslashes of Windows paths; the quotes are taken off by hand.
            for word in shlex.split(line[len(START) :], posix=False):
                words.append(word.strip('"').replace("\\", "/"))
            if words[0] != "selftest":
                commands.append(words)
    return commands


def fake_everything(monkeypatch):
    """Made-up values for the examples' variables, and fakes for MSAL, azure-identity, the judge's service
    and Direct Line."""
    keep_environment(monkeypatch)
    monkeypatch.delenv("CSEVALS_LIVE", raising=False)
    monkeypatch.delenv("CONFIDENT_API_KEY", raising=False)
    set_quiz_values(monkeypatch)
    fake_msal(monkeypatch, [TEST_USER], signed_in_as(TEST_USER))
    fake_azure_sign_in(monkeypatch)
    fake_judge_service(monkeypatch, 200, '{"object": "list", "data": []}')
    fake_service(monkeypatch, {}, {})
    monkeypatch.setenv("POLICY_TOKEN_ENDPOINT", TOKEN_ENDPOINT)
    monkeypatch.setenv("CLASSIC_TOKEN_ENDPOINT", TOKEN_ENDPOINT)
    monkeypatch.setenv("CLASSIC_DIRECTLINE_SECRET", SECRET)


def test_every_command_in_the_docs_works(monkeypatch, tmp_path, capsys):
    fake_everything(monkeypatch)
    count = 0
    for page in doc_pages():
        # Each page gets its own copy of the examples, as a reader starting from that page would have.
        sandbox = tmp_path / "-".join(page.relative_to(FOLDER).parts)  # like docs-sign-in-README.md
        for name in ["quiz", "policy", "classic"]:
            copy_example(sandbox / "examples", name)
        monkeypatch.chdir(sandbox)
        for words in commands_in(page):
            code = cli.main(words)
            printed = capsys.readouterr().out
            where = page.name + ": csevals " + " ".join(words) + " gave " + str(code) + "\n" + printed[-1500:]
            # 0 passed and 1 a case failed: both fine here. 2 only for a live command, refused without
            # CSEVALS_LIVE=1, and 3 only for doctor on a new project whose variables are not set yet.
            refused = code == 2 and REFUSED in printed
            not_set = code == 3 and words[0] == "doctor"
            assert code in [0, 1] or refused or not_set, where
            count = count + 1
    assert count > 20  # the pages really have commands in them (25 on 24 December 2026)
