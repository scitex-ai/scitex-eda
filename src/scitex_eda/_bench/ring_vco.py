"""Ring oscillator: frequency from the crossings of a transient, at one or several control voltages."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import numpy as np

from .._tools._ngspice import SimulationError
from ._common import band, check, dut, tran

POINTS = 4000


def measure_frequency(t, v, i, vdd, t_from):
    """Frequency, period spread and supply current; None when no steady full-swing oscillation is seen."""
    h = vdd / 2
    up = np.where((v[:-1] < h) & (v[1:] >= h))[0]
    tc = t[up] + (h - v[up]) / (v[up + 1] - v[up]) * (t[up + 1] - t[up])
    tc = tc[tc > t_from]
    if len(tc) < 6:
        return None
    per, w = np.diff(tc), t > tc[0]
    full = v[w].max() > 0.89 * vdd and v[w].min() < 0.11 * vdd
    if not full or np.ptp(per) / per.mean() >= 0.05:
        return None
    m = (t >= tc[0]) & (t <= tc[-1])
    return dict(
        f=float(1 / per.mean()),
        period=float(per.mean()),
        cycles=len(per),
        spread=float(np.ptp(per) / per.mean()),
        idd=float(-np.trapezoid(i[m], t[m]) / (tc[-1] - tc[0])),
    )


def oscillate(sim, d, tag, netfile, vctl, load_ff, point):
    """Simulate until enough cycles are seen. None = no steady full-swing oscillation was measured."""
    vdd, tstop = point["vdd_v"], 60e-9  # one pass covers about 150 MHz to 1.1 GHz
    step = tstop / POINTS
    for _ in range(6):
        body = "\n".join(
            [
                dut(netfile, "ring_vco"),
                f"Vdd vdd 0 pwl(0 0 0.1n {vdd})\nVc vctl 0 {vctl}",
                f"Cload out 0 {load_ff}f",
                tran(tstop, step, ["v(out)", "i(vdd)"], uic=True),
            ]
        )
        t, v, i = sim.run(d, tag, body, point["corner"], point["temp_c"])[:3]
        o = measure_frequency(t, v, i, vdd, 0.3 * tstop)
        if o and o["period"] / step < 60:  # too coarse: a finer step, and the same time to start up
            step = o["period"] / 100
            continue
        if o:
            return o
        tstop *= 4
        step = tstop / POINTS
    return None


def bench(sim, d, tag, netfile, targets, cond, point):
    o = oscillate(sim, d, tag, netfile, cond["vctl_v"], cond["load_ff"], point)
    f = o["f"] / 1e6 if o else None
    lim = band(targets["f_mhz"], targets["f_tol"])
    return dict(
        f_mhz=f,
        idd_ua=o["idd"] * 1e6 if o else None,
        checks=[check("frequency", f, "within", lim, "MHz")],
    )


def reachable(vctl, vdd) -> list:
    """The control voltages a circuit on this supply can really get: none above the supply."""
    return [v for v in vctl if v <= vdd]


def sweep(sim, d, tag, netfile, targets, cond, point, vctl, jobs=2):
    """Tuning curve {control voltage: MHz or None} and whether its range contains the target."""

    lost = {}  # not the same as None, "does not oscillate"

    def one(v):
        try:
            o = oscillate(sim, d, f"{tag}_v{v}", netfile, v, cond["load_ff"], point)
        except SimulationError as e:
            lost[str(v)] = str(e)[:200]
            return None
        return round(o["f"] / 1e6, 2) if o else None

    vctl = reachable(vctl, point["vdd_v"])
    with ThreadPoolExecutor(jobs) as ex:
        f = list(ex.map(one, vctl))
    seen = [x for x in f if x]
    covers = bool(seen) and min(seen) <= targets["f_mhz"] <= max(seen)
    r = dict(curve_mhz=dict(zip(map(str, vctl), f)), covers_target=covers)
    return dict(r, curve_not_computed=lost) if lost else r
