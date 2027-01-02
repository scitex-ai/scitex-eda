"""What an analysis line plans, and whether the data has all of it. Every simulation passes here once."""

from __future__ import annotations

import math
import re

import numpy as np

SCALE = dict(t=1e12, g=1e9, meg=1e6, k=1e3, m=1e-3, u=1e-6, n=1e-9, p=1e-12, f=1e-15)
DC_SLACK = 1e3 * np.finfo(float).eps  # dctrcurv.c: how far over its end a sweep may run
ZERO_C = 273.15
MOST = 10**6  # points of one sweep


def number(text) -> float:
    """A SPICE number: 1e-9, 10n, 10ns, 2meg."""
    m = re.fullmatch(r"([-+]?[\d.]+(?:e[-+]?\d+)?)(meg|[tgkmunpf])?[a-z]*", text.lower())
    if not m:
        raise ValueError(f"not a number in the analysis line: {text!r}")
    return float(m[1]) * SCALE.get(m[2], 1)


def analysis(body) -> list[str]:
    """Words of the one analysis line of a deck, without its dot."""
    lines = re.findall(r"^\s*\.((?:op|dc|ac|tran)\b.*)$", re.sub(r"\n\+", " ", body), re.M | re.I)
    if len(lines) != 1:
        raise ValueError(f"the deck needs one .op, .dc, .ac or .tran line, it has {len(lines)}")
    return lines[0].lower().split()


def reltol(body) -> float:
    """The relative tolerance of the deck. It also decides where an .ac sweep ends."""
    m = re.findall(
        r"^\s*\.opt\w*\b.*?\breltol\s*=\s*(\S+)", re.sub(r"\n\+", " ", body), re.M | re.I
    )
    return number(m[-1]) if m else 1e-3


def planned(words, tol=1e-3) -> np.ndarray:
    """Every value of a .dc or .ac sweep, by the loops of ngspice (dctrcurv.c, acan.c; 41 and 42 are alike)."""
    return _dc(words[1:]) if words[0] == "dc" else _ac(words[1:], tol)


def _walk(x, step, goes_on) -> np.ndarray:
    """x, step(x), step(step(x)), ... like the simulator, with its rounding."""
    out = []
    while goes_on(x):
        out.append(x)
        x = step(x)
        if len(out) > MOST:
            raise ValueError(f"the sweep has more than {MOST} points")
    return np.array(out)


def _dc(a) -> np.ndarray:
    if len(a) != 4:  # ngspice writes the inner value only: no one could see a wrong outer one
        raise ValueError(
            "a .dc line with two sweeps cannot be checked, use one deck per outer value"
        )
    start, stop, step = map(number, a[1:])
    if not step:
        raise ValueError("the step of the .dc line is zero")
    shift = ZERO_C if a[0] == "temp" else 0.0  # a temperature is swept in kelvin
    sign = math.copysign(1, step)
    x = _walk(start + shift, lambda x: x + step, lambda x: sign * (x - shift - stop) <= DC_SLACK)
    return x - shift


def _ac(a, tol) -> np.ndarray:
    n, (start, stop) = max(int(a[1]), 1), map(number, a[2:4])
    if a[0] == "lin":
        if n == 2:
            raise ValueError("ngspice computes only the first of the two points of .ac lin 2")
        if n == 1:
            return np.array([start])
        by = (stop - start) / (n - 1)
        if by <= 0:
            raise ValueError("the .ac line does not go upwards")
        return _walk(start, lambda f: f + by, lambda f: f <= stop + by * tol)
    if not 0 < start < stop:
        raise ValueError("the .ac line does not go upwards from above zero")
    if a[0] == "oct":
        by = math.exp(math.log(2) / n)
    else:  # dec: the steps are stretched to end at stop
        steps = math.floor(abs(math.log10(stop / start)) * n)
        if not steps:
            raise ValueError("the range of the .ac dec line is shorter than one step")
        by = math.exp(math.log(stop / start) / steps)
    return _walk(start, lambda f: f * by, lambda f: f <= stop + by * stop * tol)


def missing(body, axis) -> str | None:
    """What the data lacks of the planned analysis, in words. None when it is complete.

    Every value of a .dc or .ac sweep has to lie where the plan puts it. The steps of a .tran run are
    free: there the times must not go back, the first and the last have to be right, and no gap may be
    wider than the largest step that the line allows. Two times may be equal: close steps are written
    with nine digits. This hides nothing, a missing stretch is a gap however many rows there are.
    """
    words = analysis(body)
    if words[0] == "op":
        return None if len(axis) == 1 else f"{len(axis)} of 1 points"
    if words[0] != "tran":
        return _sweep(planned(words, reltol(body)), axis)
    step, stop, *rest = (number(w) for w in words[1:] if w != "uic")
    start = rest[0] if rest else 0.0
    largest = rest[1] if len(rest) > 1 else max(step, (stop - start) / 50)
    slack = 1e-3 * largest + 1e-7 * stop  # the data has nine digits
    if axis[-1] < stop - slack:
        return f"it stopped at {axis[-1]:g} s of {stop:g} s"
    if axis[0] > start + largest + slack:
        return f"it starts at {axis[0]:g} s, not at {start:g} s"
    gap = np.diff(axis)
    if len(gap) and gap.min() < 0:
        return f"the times go back at {axis[int(np.argmin(gap))]:g} s"
    if len(gap) and gap.max() > largest + slack:
        return f"times are missing after {axis[int(np.argmax(gap))]:g} s"
    return None


def _sweep(plan, axis) -> str | None:
    if len(axis) != len(plan):
        return f"{len(axis)} of {len(plan)} points"
    digits = 1e-8 * np.abs(plan)  # the data has nine digits
    gap = np.abs(np.diff(plan))
    near = np.minimum(np.append(gap, np.inf), np.insert(gap, 0, np.inf)) if len(gap) else 0 * plan
    if len(gap) and (near < 3 * digits).any():
        return "its steps are finer than the nine digits of the data"
    off = np.flatnonzero(np.abs(axis - plan) > digits + 1e-3 * near)
    return (
        f"point {off[0] + 1} is at {axis[off[0]]:g}, not at {plan[off[0]]:g}" if len(off) else None
    )
