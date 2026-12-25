"""Lets "python -m csevals" work like the csevals command."""

import sys

from csevals.cli import main

sys.exit(main())
