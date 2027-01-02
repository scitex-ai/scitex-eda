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


def points(words) -> int:
    """Number of points that a .op, .dc or .ac line has to give. Rules measured on ngspice 41 and 42."""
    kind, *a = words
    if kind == "op":
        return 1
    if kind == "dc":  # one or two sweeps, each: source start stop step
        n = 1
        for k in range(0, len(a), 4):
            start, stop, step = map(number, a[k + 1 : k + 4])
            n *= math.floor((stop - start) / step + DC_SLACK / abs(step)) + 1
        return n
    n, (start, stop) = int(a[1]), map(number, a[2:4])
    if a[0] == "lin":
        return n
    return math.floor(n * math.log(stop / start, dict(dec=10, oct=2)[a[0]]) + 1e-9) + 1


def missing(body, axis) -> str | None:
    """What the data lacks of the planned analysis, in words. None when it is complete.

    The steps of a .tran run are free, so their number is not known. There the first and the last
    time have to be right, and no gap may be wider than the largest step that the line allows.
    """
    words = analysis(body)
    if words[0] != "tran":
        want = points(words)
        return None if len(axis) == want else f"{len(axis)} of {want} points"
    step, stop, *rest = (number(w) for w in words[1:] if w != "uic")
    start = rest[0] if rest else 0.0
    largest = rest[1] if len(rest) > 1 else max(step, (stop - start) / 50)
    slack = 1e-3 * largest + 1e-7 * stop  # the data has nine digits
    if axis[-1] < stop - slack:
        return f"it stopped at {axis[-1]:g} s of {stop:g} s"
    if axis[0] > start + largest + slack:
        return f"it starts at {axis[0]:g} s, not at {start:g} s"
    gap = np.diff(axis, prepend=axis[0])
    if gap.min() < 0 or gap.max() > largest + slack:
        return f"times are missing near {axis[int(np.argmax(np.abs(gap)))]:g} s"
    return None
