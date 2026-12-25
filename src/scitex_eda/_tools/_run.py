"""Run one external program and keep everything it printed."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path


def run(cmd, cwd, log, *, env=None, timeout=1200) -> str:
    """Run cmd in cwd, write stdout and stderr to cwd/log, and return the text."""
    r = subprocess.run(
        [str(c) for c in cmd],
        cwd=cwd,
        env=dict(os.environ, OMP_NUM_THREADS="1", **(env or {})),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        timeout=timeout,
    )
    (Path(cwd) / log).write_text(r.stdout)
    return r.stdout
