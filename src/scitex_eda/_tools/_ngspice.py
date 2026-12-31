"""ngspice: run a deck, get the columns it wrote."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ._run import run

INIT = (
    "set ngbehavior=hsa\nset skywaterpdk\nset ng_nomodcheck\n"
    "set num_threads=1\noption noinit\noption klu\n"
)


@dataclass(frozen=True)
class Simulator:
    """The simulator together with the model files. Benches get this and nothing about the design."""

    tc: object
    pdk: object

    def run(self, d, tag, body, corner="tt", temp=27, seed=None, timeout=1500):
        """Simulate body (its wrdata target is @DAT@) and return the written columns.

        seed goes into the deck as an option: ngspice ignores "setseed" in .spiceinit.
        """
        s = Path(d) / "sim"
        if seed:
            s = s / f"mc_{tag}"
        s.mkdir(exist_ok=True, parents=True)
        (s / ".spiceinit").write_text(INIT)
        dat = s / f"{tag}.dat"
        dat.unlink(missing_ok=True)
        head = [f"* {tag}"]
        if seed:
            head.append(f".option seed={seed}")
        head += [self.pdk.model_lines(self.tc, corner), f".temp {temp}"]
        deck = "\n".join([*head, body.replace("@DAT@", dat.name), ".end", ""])
        (s / f"{tag}.spice").write_text(deck)
        cmd = [self.tc.ngspice, "-b", f"{tag}.spice"]
        run(cmd, s, f"{tag}.log", env=self.pdk.env(self.tc), timeout=timeout)
        if not dat.exists():
            raise RuntimeError(f"no simulation output, see {s / tag}.log")
        return read_columns(dat)


def read_columns(dat) -> np.ndarray:
    """The columns of a data file. Empty, cut or non-finite data is refused: nothing may be judged on it."""
    try:
        x = np.loadtxt(dat, ndmin=2).T
    except ValueError as e:
        raise RuntimeError(f"unreadable simulation output {dat}: {e}") from e
    if not x.size or not np.isfinite(x).all():
        raise RuntimeError(f"empty or non-finite simulation output {dat}")
    return x


def read_ports(netfile, name) -> list[str]:
    """Port order of a subcircuit, from the netlist file itself."""
    text = re.sub(r"\n\+", " ", Path(netfile).read_text())
    m = re.search(rf"^\.subckt {re.escape(name)} (.*)$", text, re.M | re.I)
    if not m:
        raise ValueError(f"no subcircuit {name} in {netfile}")
    return m[1].split()
