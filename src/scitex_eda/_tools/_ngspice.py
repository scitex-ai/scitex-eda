"""ngspice: run a deck, get the columns it wrote."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ._run import ProgramError, run

INIT = (
    "set ngbehavior=hsa\nset skywaterpdk\nset ng_nomodcheck\n"
    "set num_threads=1\noption noinit\noption klu\n"
)


class SimulationError(RuntimeError):
    """The simulation did not finish. Nothing is known about the circuit: this is not a missed target."""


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
        try:
            text = run(cmd, s, f"{tag}.log", env=self.pdk.env(self.tc), timeout=timeout)
        except subprocess.TimeoutExpired as e:
            raise SimulationError(f"{tag}: no end after {timeout} s") from e
        except ProgramError as e:
            raise SimulationError(str(e)) from e
        if not dat.exists():
            raise SimulationError(f"no simulation output, see {s / tag}.log")
        x = read_columns(dat)
        refuse_partial(body, text, x[0], s / f"{tag}.log")
        return x


def refuse_partial(body, text, axis, log):
    """After a break-off ngspice still writes what it has. A part must not be judged as the whole.

    The exit status does not show it: ngspice 41 and 42 end with status 0 after an aborted simulation.
    """
    if re.search(r"simulation\(s\) aborted|Timestep too small", text):
        raise SimulationError(f"the simulation broke off at {axis[-1]:g}, see {log}")
    if _stopped_early(body, axis[-1]):
        raise SimulationError(f"the simulation stopped at {axis[-1]:g}, see {log}")


SCALE = dict(t=1e12, g=1e9, meg=1e6, k=1e3, m=1e-3, u=1e-6, n=1e-9, p=1e-12, f=1e-15)


def _number(text) -> float:
    """A SPICE number: 1e-9, 10n, 10ns, 2meg."""
    m = re.fullmatch(r"([-+]?[\d.]+(?:e[-+]?\d+)?)(meg|[tgkmunpf])?[a-z]*", text.lower())
    if not m:
        raise ValueError(f"not a number in the analysis line: {text!r}")
    return float(m[1]) * SCALE.get(m[2], 1)


def _stopped_early(body, last) -> bool:
    """Compare the last point with the end that the .tran or .dc line plans. A sweep may run downwards."""
    if m := re.search(r"^\s*\.tran\s+\S+\s+(\S+)", body, re.M | re.I):
        return bool(last < _number(m[1]) * (1 - 1e-4))
    if m := re.search(r"^\s*\.dc\s+\S+\s+\S+\s+(\S+)\s+(\S+)", body, re.M | re.I):
        return bool(abs(last - _number(m[1])) > abs(_number(m[2])) * (1 + 1e-6))
    return False


def read_columns(dat) -> np.ndarray:
    """The columns of a data file. Empty, cut or non-finite data is refused: nothing may be judged on it."""
    try:
        x = np.loadtxt(dat, ndmin=2).T
    except ValueError as e:
        raise SimulationError(f"unreadable simulation output {dat}: {e}") from e
    if not x.size or not np.isfinite(x).all():
        raise SimulationError(f"empty or non-finite simulation output {dat}")
    return x


def read_ports(netfile, name) -> list[str]:
    """Port order of a subcircuit, from the netlist file itself."""
    text = re.sub(r"\n\+", " ", Path(netfile).read_text())
    m = re.search(rf"^\.subckt {re.escape(name)} (.*)$", text, re.M | re.I)
    if not m:
        raise ValueError(f"no subcircuit {name} in {netfile}")
    return m[1].split()
