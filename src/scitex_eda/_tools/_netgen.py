"""netgen: layout versus schematic."""

from __future__ import annotations

import re
from pathlib import Path

from ._magic import count_fets, extract_devices
from ._run import run

BAD = ("Property errors", "do not match", "Mismatch", "failed pin matching", "disconnected")


def read_lvs(report: Path) -> dict:
    """netgen's own verdict, plus every warning phrase that must not appear in a match."""
    text = report.read_text() if report.exists() else ""
    flags = [k for k in BAD if k in text]
    final = re.findall(r"Final result: .*", text)
    return dict(
        match="Circuits match uniquely." in text and not flags,
        final=final[-1] if final else "none",
        flags=flags,
    )


def lvs(tc, pdk, d: Path, name: str, schematic: str, devices: int) -> dict:
    """Extract the devices of the layout and compare them with the schematic text."""
    sch, report = d / f"{name}_sch.spice", d / "lvs.rpt"
    sch.write_text(schematic)
    report.unlink(missing_ok=True)
    layout = extract_devices(tc, pdk, d, name)
    pair = [f"{layout.name} {name}", f"{sch.name} {name}"]
    cmd = [tc.netgen, "-batch", "lvs", *pair, pdk.netgen_setup(tc), report.name]
    run(cmd, d, "3_lvs.log", env=pdk.env(tc))
    r = read_lvs(report)
    in_layout = count_fets(layout.read_text(), pdk.fet)
    in_schematic = count_fets(schematic, pdk.fet)
    r["match"] = r["match"] and in_layout == in_schematic == devices and devices > 0
    r.update(devices_layout=in_layout, devices_schematic=in_schematic, devices_expected=devices)
    return r
