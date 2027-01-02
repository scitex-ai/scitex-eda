"""Is the toolchain usable? Versions are read from the programs, and Magic has to load the PDK cleanly."""

from __future__ import annotations

import re
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ._pdk import get_pdk
from ._tools import _magic
from ._tools._config import ToolchainError, load_toolchain
from ._tools._run import run


@dataclass
class ToolchainReport:
    ok: bool = False
    pdk: str = ""
    versions: dict = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _first(pattern, text):
    m = re.search(pattern, text)
    return m[1] if m else "unknown"


def check_toolchain(pdk: str = "sky130A") -> ToolchainReport:
    """Find the programs and PDK files, read the versions, and refuse a Magic that is too old."""
    kit, rep = get_pdk(pdk), ToolchainReport(pdk=pdk)
    try:
        tc = load_toolchain()
    except ToolchainError as e:
        rep.problems = str(e).split("; ")
        return rep
    rep.problems += [f"PDK file missing: {f}" for f in kit.files(tc) if not f.is_file()]
    if rep.problems:
        return rep
    with tempfile.TemporaryDirectory(prefix="scitex-eda-") as tmp:
        d = Path(tmp)
        try:
            log = _magic.magic(tc, kit, d, "0_version", 'puts "tech [tech name]"')
            rep.versions["magic"] = ".".join(map(str, _magic.read_version(log)))
        except ToolchainError as e:
            rep.problems.append(str(e))
        out = run([tc.klayout, "-v"], d, "klayout.log", timeout=60, check=False)
        rep.versions["klayout"] = _first(r"KLayout ([\d.]+)", out)
        out = run([tc.ngspice, "-v"], d, "ngspice.log", timeout=60, check=False)
        rep.versions["ngspice"] = _first(r"ngspice-(\S+)", out)
        out = run([tc.netgen, "-batch", "quit"], d, "netgen.log", timeout=60, check=False)
        rep.versions["netgen"] = _first(r"Netgen ([\d.]+)", out)
    rep.problems += [
        f"{k}: version not readable" for k, v in rep.versions.items() if v == "unknown"
    ]
    rep.ok = not rep.problems
    return rep
