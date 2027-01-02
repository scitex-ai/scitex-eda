"""Stimuli, measurements and the form of a check."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from .._tools._ngspice import read_ports


def check(name, value, op, limit, unit="") -> dict:
    """One requirement compared with one measured value. A value that could not be measured is not met."""
    ops = {"<=": lambda: value <= limit, ">=": lambda: value >= limit}
    if op == "within":
        met = value is not None and limit[0] <= value <= limit[1]
    else:
        met = value is not None and bool(ops[op]())
    if isinstance(value, float):
        value = float(value)
    return dict(name=name, value=value, op=op, limit=limit, unit=unit, met=bool(met))


def not_computed(c, reason) -> dict:
    """The same requirement when a simulation did not finish: no value, not met, and not a miss either."""
    return dict(c, value=None, met=False, not_computed=reason)


def band(target, tol):
    return [target * (1 - tol), target * (1 + tol)]


def dut(netfile, name):
    ports = " ".join(read_ports(netfile, name))
    return f'.include "{Path(netfile).resolve()}"\nXdut {ports} {name}\nVss vss 0 0'


def control(probes):
    return f".control\nrun\nset wr_singlescale\nwrdata @DAT@ {' '.join(probes)}\nquit\n.endc"


def tran(tstop, step, probes, start=0.0, uic=False):
    tail = " uic" if uic else ""
    return f".tran {step:g} {tstop:g} {start:g} {step:g}{tail}\n{control(probes)}"


def pwl(name, node, pts):
    s = [f"{t:.6g} {v:.6g}" for t, v in pts]
    rows = ["+ " + " ".join(s[i : i + 6]) for i in range(0, len(s), 6)]
    return f"{name} {node} 0 pwl(\n" + "\n".join(rows) + ")"


def bits_to_pts(levels, ui, rise, t0=0.0):
    """Piecewise-linear points of a level sequence with finite edges."""
    pts = [(0.0, levels[0])]
    for i in range(1, len(levels)):
        if levels[i] != levels[i - 1]:
            t = t0 + i * ui
            pts += [(t - rise / 2, levels[i - 1]), (t + rise / 2, levels[i])]
    return pts


def prbs7(n, seed=0x5A):
    """Pseudo-random bits, x^7 + x^6 + 1, period 127."""
    r, out = seed, []
    for _ in range(n):
        b = ((r >> 6) ^ (r >> 5)) & 1
        r = ((r << 1) | b) & 0x7F
        out.append(b)
    return out


def crossings(t, v, lvl=0.0):
    """Interpolated times at which v crosses lvl, in both directions."""
    i = np.where((v[:-1] < lvl) != (v[1:] < lvl))[0]
    return t[i] + (lvl - v[i]) / (v[i + 1] - v[i]) * (t[i + 1] - t[i])


def eye(t, v, bits, ui, skip=4):
    """Eye of a differential waveform against the bits that were sent."""
    tc = crossings(t, v)
    tc = tc[tc > skip * ui]
    if len(tc) < 10:
        return dict(ok=False, why="no transitions")
    ph = np.exp(2j * np.pi * tc / ui).mean()
    base = (np.angle(ph) / (2 * np.pi)) % 1.0
    dev = (tc / ui - base + 0.5) % 1.0 - 0.5
    n = len(bits) - 2
    centre = (np.arange(skip, n) + base + 0.5) * ui
    v0 = np.interp(centre, t, v)
    errs = {}  # latency in whole bits must be constant: find it once, then count errors
    for lat in (-1, 0, 1, 2):  # -1: an edge just before the boundary wraps the phase by one bit
        sent = np.array(bits)[np.arange(skip, n) - lat]
        errs[lat] = int(((v0 > 0) != (sent > 0)).sum())
    lat = min(errs, key=errs.get)
    one, zero = v0[v0 > 0], v0[v0 <= 0]
    return dict(
        ok=True,
        bit_errors=errs[lat],
        bits=len(v0),
        eye_height_mv=float((one.min() - zero.max()) * 1e3),
        eye_width_ui=float(1 - np.ptp(dev)),
        jitter_pp_ps=float(np.ptp(dev) * ui * 1e12),
        swing_mv=float((np.median(one) - np.median(zero)) / 2 * 1e3),
    )
