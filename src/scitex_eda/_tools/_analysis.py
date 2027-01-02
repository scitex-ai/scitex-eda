"""What an analysis line plans, and whether the data has all of it. Every simulation passes here once.

Two things are not read from the deck, because comments, repeated options and included files can make
any reader of ours wrong. ngspice says them itself in its log: how many analyses ran with how many
rows, and the relative tolerance that decides where an .ac sweep ends.
"""

from __future__ import annotations

import math
import re

import numpy as np

SCALE = dict(t=1e12, g=1e9, meg=1e6, k=1e3, m=1e-3, u=1e-6, n=1e-9, p=1e-12, f=1e-15)
DC_SLACK = 1e3 * np.finfo(float).eps  # dctrcurv.c: how far over its end a sweep may run
ZERO_C = 273.15
MOST = 10**6  # points of one sweep


def number(text) -> float:
    """A SPICE number: 1e-9, 10n, 10ns, 2meg. Anything that ngspice might read in another way is refused."""
    m = re.fullmatch(
        r"([-+]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:e[-+]?[0-9]{1,3})?)(meg|[tgkmunpf])?(?:s|v|hz)?",
        text.lower(),
    )
    value = float(m[1]) * SCALE.get(m[2], 1) if m else math.nan
    if value and not 1e-30 < abs(value) < 1e30:  # also true for what is no number
        raise ValueError(f"not a usable number in the analysis line: {text!r}")
    return value


NUM, NAME, N = r"[ \t]+[-+.0-9][-+.0-9a-z]*", r"[ \t]+[a-z][.\w]*", r"[ \t]+[1-9][0-9]{0,6}"
PLAIN = re.compile(  # the whole line: a known analysis, its words, nothing else
    rf"[ \t]*\.(op|dc(?:{NAME}(?:{NUM}){{3}}){{1,2}}|ac[ \t]+(?:dec|oct|lin){N}(?:{NUM}){{2}}"
    rf"|tran(?:{NUM}){{2,4}}(?:[ \t]+uic)?)[ \t]*\r?",
    re.I | re.A,
)


def analysis(body) -> list[str]:
    """Words of the one analysis line of a deck, without its dot. Only a plain line is accepted."""
    lines = body.split("\n")
    at = [k for k, x in enumerate(lines) if re.match(r"\s*\.(op|dc|ac|tran)\b", x, re.I)]
    if len(at) != 1:
        raise ValueError(f"the deck needs one .op, .dc, .ac or .tran line, it has {len(at)}")
    plain = PLAIN.fullmatch(lines[at[0]])
    after = next((x for x in lines[at[0] + 1 :] if x.strip() and x.lstrip()[0] != "*"), "")
    if not plain or after.lstrip().startswith("+"):
        raise ValueError(f"write the analysis in one plain line without a remark: {lines[at[0]]!r}")
    return plain[1].lower().split()


def ask(body) -> str:
    """The deck, with the question for the options that ngspice used. Only the end of an .ac sweep needs it."""
    if analysis(body)[0] != "ac":
        return body
    asked, n = re.subn(r"^[ \t]*run[ \t]*$", "run\noption", body, flags=re.M | re.I)
    if n != 1:
        raise ValueError("the control part of an .ac deck needs exactly one line 'run'")
    return asked


def reltol(said) -> float:
    """The relative tolerance that ngspice used, from its answer."""
    m = re.findall(r"^reltol\s+\(current\)\s*=\s*(\S+)\s*$", said, re.M)
    if len(m) != 1:
        raise ValueError("ngspice did not say its relative tolerance")
    if not 0 < (tol := float(m[0])) < 1:
        raise ValueError(f"ngspice said a relative tolerance of {m[0]}")
    return tol


def planned(words, tol=1e-3) -> np.ndarray:
    """Every value of a .dc or .ac sweep, by the loops of ngspice (dctrcurv.c, acan.c; 41 and 42 are alike)."""
    if words[0] not in ("dc", "ac"):
        raise ValueError(f"only a .dc or .ac line has planned values, not .{words[0]}")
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
    n, (start, stop) = int(a[1]), map(number, a[2:4])
    if a[0] == "lin":
        if n == 2:
            raise ValueError("ngspice computes only the first of the two points of .ac lin 2")
        if n == 1:
            return np.array([start])
        by = (stop - start) / (n - 1)
        if start < 0 or by <= 0:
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


def missing(body, axis, said) -> str | None:
    """What the data lacks of the planned analysis, in words. None when it is complete. said: ngspice's log.

    Every value of a .dc or .ac sweep has to lie where the plan puts it. The steps of a .tran run are
    free: there the times must not go back, the first and the last have to be right, and no gap may be
    wider than the largest step that the line allows. Two times may be equal: close steps are written
    with nine digits. This hides nothing, a missing stretch is a gap however many rows there are.
    """
    words = analysis(body)
    rows = [int(n) for n in re.findall(r"^No\. of Data Rows : (\d+)\s*$", said, re.M)]
    if len(rows) != 1:
        return f"ngspice reports {len(rows)} finished analyses, not one"
    if rows[0] != len(axis):
        return f"{len(axis)} rows in the file, ngspice computed {rows[0]}"
    if not len(axis) or not np.isfinite(axis).all():
        return "rows are empty or not numbers"
    if words[0] == "op":
        return None if len(axis) == 1 else f"{len(axis)} of 1 points"
    if words[0] != "tran":
        if words[0] == "dc":
            return _sweep(planned(words), axis)
        tol = reltol(said)  # printed with six digits
        plans = [planned(words, tol * k) for k in (1 - 1e-5, 1, 1 + 1e-5)]
        if len({len(p) for p in plans}) > 1:
            raise ValueError("the .ac line ends too close to the tolerance, move its end a little")
        return _sweep(plans[1], axis)
    step, stop, *rest = map(number, words[1 : -1 if words[-1] == "uic" else None])
    start = rest[0] if rest else 0.0
    if min([step, *rest[1:]]) <= 0 or not 0 <= start < stop:
        raise ValueError("the times of the .tran line do not go upwards")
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
