"""Receive slicer: memory pattern (small bit after big bit), decision delay, offset by a slow staircase."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import numpy as np

from .._tools._ngspice import SimulationError
from ._common import bits_to_pts, check, crossings, dut, not_computed, prbs7, pwl, tran


def bench(sim, d, tag, netfile, targets, cond, point, nbits=40, big=0.3):
    """Every second bit is small (vin_min) after a 300 mV bit: the worst memory. Then the offset ramp."""
    ui = 1e-9 / targets["rate_gbps"]
    b, small = prbs7(nbits), targets["vin_min_mv"] * 1e-3
    diff = [(1 if x else -1) * (small if i % 2 else big) for i, x in enumerate(b)]
    t, q, qb, _ = _slice(sim, d, tag, netfile, cond, point, ui, diff)
    want, k = np.array(b), np.arange(2, nbits - 1)
    ts = (k + 0.5) * ui  # rising clock edges at mid bit
    got = np.interp(ts + 0.95 * ui, t, q - qb) > 0
    err = int((got != (want[k] > 0)).sum())
    tx, delays = crossings(t, q - qb), []
    for j in k:
        if want[j] != want[j - 1]:  # the output has to change
            c = tx[(tx > (j + 0.5) * ui) & (tx < (j + 1.5) * ui)]
            delays.append((c[0] - (j + 0.5) * ui) if len(c) else np.inf)
    delay = float(max(delays) * 1e12)
    delay = delay if np.isfinite(delay) else None
    off = measure_offset(sim, d, tag + "_off", netfile, targets, cond, point)
    offset = off["offset_mv"] if off else None
    lim = targets["sys_offset_max_mv"]
    return dict(
        bits=len(k),
        bit_errors=err,
        delay_max_ps=delay,
        sys_offset_mv=offset,
        hysteresis_mv=off["hysteresis_mv"] if off else None,
        checks=[
            check("bit errors", err, "<=", 0),
            check("decision delay", delay, "<=", targets["delay_max_ps"], "ps"),
            check("offset", offset, "within", [-lim, lim], "mV"),
        ],
    )


def _slice(sim, d, tag, netfile, cond, point, ui, diff, seed=None):
    cr, vcm, vdd, n = cond["clk_rise_ps"] * 1e-12, cond["vcm_v"], point["vdd_v"], len(diff)
    body = [
        dut(netfile, "rx_slicer"),
        f"Vdd vdd 0 {vdd}",
        f"Vck clk 0 pulse(0 {vdd} {0.5 * ui - cr / 2:g} {cr:g} {cr:g} {0.5 * ui - cr:g} {ui:g})",
        pwl("Vp", "inp", bits_to_pts([vcm + x / 2 for x in diff], ui, 0.1 * ui)),
        pwl("Vn", "inn", bits_to_pts([vcm - x / 2 for x in diff], ui, 0.1 * ui)),
        f"Cq q 0 {cond['load_ff']}f\nCqb qb 0 {cond['load_ff']}f",
        tran(n * ui, ui / 200, ["v(q)", "v(qb)", "v(clk)"]),
    ]
    return sim.run(d, tag, "\n".join(body), point["corner"], point["temp_c"], seed)


def measure_offset(sim, d, tag, netfile, targets, cond, point, span=15.0, step=0.5, seed=None):
    """Input offset: staircase up, then down, one decision per step; mean of both trip points.

    With a seed the devices get random mismatch at the typical corner. None = outside the ramp.
    """
    ui = 1e-9 / targets["rate_gbps"]
    up = np.arange(-span, span + step / 2, step)
    lv = np.concatenate([[-300, -300], up, [300, 300], up[::-1], [-300, -300]])
    if seed:
        point = dict(point, corner="mm_fast")
    t, q, qb, _ = _slice(sim, d, tag, netfile, cond, point, ui, list(lv * 1e-3), seed)
    k = np.arange(len(lv) - 1)
    got = np.interp((k + 0.5) * ui + 0.95 * ui, t, q - qb) > 0
    g1, g2 = got[2 : 2 + len(up)], got[4 + len(up) : 4 + 2 * len(up)]
    if g1.all() or not g1.any() or g2.all() or not g2.any():
        return None
    trip1 = up[np.argmax(g1)] - step / 2
    trip2 = up[::-1][np.argmax(~g2)] + step / 2
    return dict(offset_mv=float((trip1 + trip2) / 2), hysteresis_mv=float((trip1 - trip2) / 2))


def measure_mismatch(sim, d, netfile, targets, cond, point, runs=40, jobs=2):
    """Spread of the offset over seeded mismatch draws. 40 runs give sigma to about 11 % (1 s.e.)."""

    lost = []

    def one(s):
        try:
            return measure_offset(
                sim, d, f"s{s}", netfile, targets, cond, point, span=30, step=1.0, seed=s
            )
        except SimulationError as e:
            lost.append(f"draw {s}: {e}"[:200])
            return None

    with ThreadPoolExecutor(jobs) as ex:
        v = list(ex.map(one, range(1, runs + 1)))
    x = np.array([a["offset_mv"] for a in v if a is not None])
    ok = len(x) == runs
    sigma = float(x.std(ddof=1)) if len(x) > 1 else None
    c = check("offset sigma", sigma if ok else None, "<=", targets["sigma_offset_max_mv"], "mV")
    if lost:
        c = not_computed(c, f"{len(lost)} of {runs} draws could not be simulated, first: {lost[0]}")
    return dict(
        runs=runs,
        outside_ramp=runs - len(x) - len(lost),
        not_simulated=len(lost),
        mean_mv=float(x.mean()) if len(x) else None,
        sigma_mv=sigma,
        values=x.tolist(),
        checks=[c],
    )
