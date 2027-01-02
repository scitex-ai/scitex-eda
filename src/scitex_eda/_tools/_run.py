"""Run one external program and keep everything it printed."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path


class ProgramError(RuntimeError):
    """An external program ended with an error, or was ended by the system. What it wrote may be incomplete."""


def run(cmd, cwd, log, *, env=None, timeout=1200, check=True) -> str:
    """Run cmd in cwd, write stdout and stderr to cwd/log, and return the text.

    An exit status other than 0 raises ProgramError, also when the output looks whole. check=False is
    only for reading a version.
    """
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
    if check and r.returncode:
        how = f"signal {-r.returncode}" if r.returncode < 0 else f"exit status {r.returncode}"
        raise ProgramError(f"{Path(str(cmd[0])).name} ended with {how}, see {Path(cwd) / log}")
    return r.stdout
