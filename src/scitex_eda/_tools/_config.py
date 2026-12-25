"""Where the external programs and the PDK are. No built-in path: a missing one is an error, never a guess."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

ENV_PDK_ROOT = "SCITEX_EDA_PDK_ROOT"
ENV_TOOLS = {
    "magic": "SCITEX_EDA_MAGIC",
    "klayout": "SCITEX_EDA_KLAYOUT",
    "netgen": "SCITEX_EDA_NETGEN",
    "ngspice": "SCITEX_EDA_NGSPICE",
}


class ToolchainError(RuntimeError):
    """A program or the PDK is missing, too old, or did not load cleanly."""


@dataclass(frozen=True)
class Toolchain:
    magic: Path
    klayout: Path
    netgen: Path
    ngspice: Path
    pdk_root: Path


def find_tool(name: str) -> Path:
    """Path of a program: its environment variable if set, else the search path."""
    var = ENV_TOOLS[name]
    value = os.environ.get(var)
    if value:
        path = Path(value).expanduser()
        if not (path.is_file() and os.access(path, os.X_OK)):
            raise ToolchainError(f"{var}={value} is not an executable file")
        return path.resolve()
    found = shutil.which(name)
    if not found:
        raise ToolchainError(f"{name} not found: install it or set {var}")
    return Path(found)


def load_toolchain() -> Toolchain:
    """Locate the four programs and the PDK root; collect every problem before failing."""
    problems, found = [], {}
    for name in ENV_TOOLS:
        try:
            found[name] = find_tool(name)
        except ToolchainError as e:
            problems.append(str(e))
    root = os.environ.get(ENV_PDK_ROOT)
    if not root:
        problems.append(f"{ENV_PDK_ROOT} is not set (the folder that contains sky130A)")
    elif not Path(root).expanduser().is_dir():
        problems.append(f"{ENV_PDK_ROOT}={root} is not a folder")
    if problems:
        raise ToolchainError("; ".join(problems))
    return Toolchain(pdk_root=Path(root).expanduser().resolve(), **found)
