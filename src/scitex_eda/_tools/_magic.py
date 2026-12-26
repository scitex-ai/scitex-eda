"""Magic: layout to GDS, design-rule check, extraction. Verdicts are read from the files Magic writes."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from ._config import ToolchainError
from ._run import run

BAD_LOAD = ("contained errors", "Bad section", "find include file", "requires magic")
CAP_LINE = re.compile(r"^C\d+ \S+ \S+ ([\d.e+-]+)([afp]?)", re.M)
FEMTO = {"a": 1e-3, "f": 1, "p": 1e3, "": 1e15}

DRC_TCL = """drc off
gds read {name}.gds
load {name}
select top cell
drc style drc(full)
drc euclidean on
drc check
drc catchup
set f [open drc_magic.rpt w]
puts $f "style [drc list style]"
puts $f "bbox [box values]"
set n 0
foreach {{why boxes}} [drc listall why] {{ puts $f "RULE $why : [llength $boxes]"; incr n [llength $boxes]; foreach b $boxes {{puts $f "   $b"}} }}
puts $f "TOTAL_ERRORS $n"
close $f"""

ANTENNA_TCL = """drc off
gds read {name}.gds
load {name}
select top cell
expand
extract do local
extract no all
extract all
feedback clear
antennacheck
set f [open ../antenna_magic.rpt w]
puts $f "bbox [box values]"
puts $f "ANTENNA_MARKERS [feedback count]"
close $f"""

LVS_TCL = """drc off
gds read {name}.gds
load {name}
extract unique notopports
extract all
ext2spice lvs
ext2spice -o {name}_lvs.spice"""

PEX_TCL = """drc off
gds read {name}.gds
load {name}
extract unique notopports
extresist threshold 0
extresist minresist 0
extresist mindelay 0
extract do resistance
extract all
ext2spice lvs
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice extresist on
ext2spice -o ../{name}_pex.spice"""

CONLY_TCL = """drc off
gds read {name}.gds
load {name}
extract unique notopports
extract all
ext2spice lvs
ext2spice cthresh 0
ext2spice -o ../{name}_conly.spice"""


def read_version(log: str) -> tuple[int, int, int] | None:
    """(8, 3, 720) from Magic's banner, None when there is none."""
    m = re.search(r"Magic (\d+)\.(\d+) revision (\d+)", log)
    return tuple(int(x) for x in m.groups()) if m else None


def check_log(log: str, minimum: tuple[int, int, int]) -> tuple[int, int, int]:
    """Refuse an old Magic and a technology file that did not load cleanly. Returns the version found."""
    found = read_version(log)
    if found is None:
        raise ToolchainError("no Magic version in the log; Magic did not start")
    if found < minimum:
        raise ToolchainError(
            f"Magic {'.'.join(map(str, found))} is older than the required "
            f"{'.'.join(map(str, minimum))}: its extracted capacitances are not trusted"
        )
    for bad in BAD_LOAD:
        if bad in log:
            raise ToolchainError(f"Magic technology file did not load cleanly: {bad!r}")
    return found


def magic(tc, pdk, d: Path, name: str, tcl: str) -> str:
    """Run a Tcl script in batch mode; log and script stay in d."""
    (d / f"{name}.tcl").write_text(tcl + "\nquit -noprompt\n")
    cmd = [tc.magic, "-dnull", "-noconsole", "-rcfile", pdk.magicrc(tc), f"{name}.tcl"]
    log = run(cmd, d, f"{name}.log", env=pdk.env(tc))
    check_log(log, pdk.min_magic)
    return log


def has_shapes(gds: Path) -> bool:
    """True when the GDS file has at least one polygon (record BOUNDARY, 4 bytes long)."""
    return gds.exists() and b"\x00\x04\x08\x00" in gds.read_bytes()


def write_gds(tc, pdk, d: Path, name: str, commands: list[str]) -> None:
    """Draw the cell from paint commands and write GDS. Stale files are removed first."""
    for ext in ("gds", "mag", "ext", "res.ext"):
        (d / f"{name}.{ext}").unlink(missing_ok=True)
    body = [f"load {name}", "drc off", *commands, f"save {name}", f"gds write {name}.gds"]
    magic(tc, pdk, d, "1_layout", "\n".join(body))
    gds = d / f"{name}.gds"
    if not has_shapes(gds):
        raise RuntimeError(f"{gds} was not written")


def read_drc(report: Path) -> dict:
    """Error count and rules from drc_magic.rpt. A missing or cut report is not a clean one."""
    if not report.exists():
        return dict(count=None, rules=[])
    text = report.read_text()
    m = re.search(r"TOTAL_ERRORS (\d+)", text)
    return dict(count=int(m[1]) if m else None, rules=re.findall(r"RULE (.*)", text))


def drc(tc, pdk, d: Path, name: str) -> dict:
    """Magic's full design-rule check on the GDS read back."""
    report = d / "drc_magic.rpt"
    report.unlink(missing_ok=True)
    magic(tc, pdk, d, "2_drc", DRC_TCL.format(name=name))
    return read_drc(report)


def read_antenna(report: Path) -> dict:
    """Number of markers from antenna_magic.rpt; None when the check did not finish."""
    m = re.search(r"ANTENNA_MARKERS (\d+)", report.read_text()) if report.exists() else None
    return dict(count=int(m[1]) if m else None)


def antenna(tc, pdk, d: Path, name: str) -> dict:
    """Wire area against gate area, layer by layer. Wires outside the cell are not known here.

    Magic also returns quietly when it did not check anything, so its last line is required.
    """
    report = d / "antenna_magic.rpt"
    report.unlink(missing_ok=True)
    s = _copy_gds(d, name, "antenna")
    log = magic(tc, pdk, s, "2_antenna", ANTENNA_TCL.format(name=name))
    if "antennacheck finished" not in log:
        report.unlink(missing_ok=True)
    return read_antenna(report)


def extract_devices(tc, pdk, d: Path, name: str) -> Path:
    """Netlist of the drawn devices for LVS."""
    out = d / f"{name}_lvs.spice"
    out.unlink(missing_ok=True)
    magic(tc, pdk, d, "3_extract", LVS_TCL.format(name=name))
    return out


def _copy_gds(d: Path, name: str, sub: str) -> Path:
    s = d / sub
    s.mkdir(exist_ok=True)
    shutil.copyfile(d / f"{name}.gds", s / f"{name}.gds")
    return s


def _extract_in(tc, pdk, d: Path, name: str, sub: str, tcl: str, out: str) -> Path:
    (d / out).unlink(missing_ok=True)
    s = _copy_gds(d, name, sub)
    magic(tc, pdk, s, "4_pex", tcl.format(name=name))
    return d / out


def extract_rc(tc, pdk, d: Path, name: str) -> Path:
    """Parasitic netlist with distributed wire resistance and every capacitor."""
    return _extract_in(tc, pdk, d, name, "pex", PEX_TCL, f"{name}_pex.spice")


def extract_c(tc, pdk, d: Path, name: str) -> Path:
    """Parasitic netlist with capacitors only (cross-check of extract_rc)."""
    return _extract_in(tc, pdk, d, name, "pex_conly", CONLY_TCL, f"{name}_conly.spice")


def summarize_netlist(path: Path, fet: re.Pattern) -> dict:
    """Numbers of resistors, capacitors and transistors, and the total capacitance in fF."""
    text = Path(path).read_text()
    caps = CAP_LINE.findall(text)
    return dict(
        resistors=len(re.findall(r"^R\d", text, re.M)),
        capacitors=len(caps),
        total_c_ff=round(sum(float(v) * FEMTO[u] for v, u in caps), 2),
        fets=count_fets(text, fet),
    )


def count_fets(text: str, fet: re.Pattern) -> int:
    return sum(1 for line in text.splitlines() if fet.match(line))
