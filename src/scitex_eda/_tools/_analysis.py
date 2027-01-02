"""What an analysis line plans, and whether the data has all of it. Every simulation passes here once."""

from __future__ import annotations

import math
import re

import numpy as np

SCALE = dict(t=1e12, g=1e9, meg=1e6, k=1e3, m=1e-3, u=1e-6, n=1e-9, p=1e-12, f=1e-15)
DC_SLACK = 2.3e-13  # how far over its end ngspice lets a sweep run because of rounding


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


def planned(words) -> np.ndarray:
    """Every sweep value that a .dc or .ac line has to give. Rules measured on ngspice 41 and 42."""
    kind, *a = words
    if kind == "dc":
        if len(a) != 4:  # ngspice writes the inner value only: no one could see a wrong outer one
            raise ValueError(
                "a .dc line with two sweeps cannot be checked, use one deck per outer value"
            )
        start, stop, step = map(number, a[1:])
        return start + step * np.arange(
            math.floor((stop - start) / step + DC_SLACK / abs(step)) + 1
        )
    n, (start, stop) = int(a[1]), map(number, a[2:4])
    if a[0] == "lin":
        return np.linspace(start, stop, n)
    steps = math.floor(n * math.log(stop / start, dict(dec=10, oct=2)[a[0]]) + 1e-9)
    if a[0] == "oct":
        return start * 2.0 ** (np.arange(steps + 1) / n)
    return np.geomspace(start, stop, steps + 1)  # ngspice stretches the steps to end at stop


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
        return _sweep(planned(words), axis)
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
    digits = 1e-8 * np.abs(plan).max()  # the data has nine digits
    slack = digits + 1e-3 * (np.abs(np.diff(plan)).min() if len(plan) > 1 else 0)
    if len(plan) > 1 and np.abs(np.diff(plan)).min() < 3 * digits:
        return "its steps are finer than the nine digits of the data"
    off = np.flatnonzero(np.abs(axis - plan) > slack)
    return (
        f"point {off[0] + 1} is at {axis[off[0]]:g}, not at {plan[off[0]]:g}" if len(off) else None
    )
