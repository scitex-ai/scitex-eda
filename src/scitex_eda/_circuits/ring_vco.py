"""Ring oscillator of current-starved inverters: topology and sizing."""

from __future__ import annotations

import math

from .._bench import ring_vco as _bench
from ._base import Circuit

STEP, L_MAX, STAGES = 0.005, 2.0, (3, 11)


def topology(p, lmin):
    """Bias column, an odd ring of starved stages, two buffers."""
    n = p["stages"]
    if n % 2 != 1 or n < 3:
        raise ValueError("a ring needs an odd number of stages, at least 3")
    c = [dict(kind="bias", wn=p["wn"], wp=p["wp"], ls=p["ls"], y="vbp")]
    for i in range(n):
        size = dict(wn=p["wn"], wp=p["wp"], ls=p["ls"], li=p["li"])
        c.append(dict(kind="stage", **size, a=f"n{(i - 1) % n}", y=f"n{i}"))
    c.append(dict(kind="inv", wn=p["wbn"], wp=p["wbp"], li=lmin, a=f"n{n - 1}", y="b0"))
    c.append(dict(kind="inv", wn=p["wbn"], wp=p["wbp"], li=lmin, a="b0", y="out"))
    ports = ["vctl", "out", "vdd", "vss"]
    return dict(name="ring_vco", ports=ports, probe="out", feedback=n, cols=c)


def _model(ctx, d, p, wire):
    """Frequency in MHz of the schematic with the wire capacitance seen so far."""
    d.mkdir(parents=True, exist_ok=True)
    f = d / "size.spice"
    f.write_text(ctx.netlist(p, wire))
    c = ctx.conditions
    o = _bench.oscillate(ctx.sim, d, "size", f, c["vctl_v"], c["load_ff"], ctx.point)
    return o["f"] / 1e6 if o else None


def _next_length(seen, goal):
    """Secant step on log(frequency) over log(length). Model bins can bend the curve: then a typical slope."""
    pts = sorted(seen.items(), key=lambda kv: abs(math.log(kv[1] / goal)))[:2]
    k = -0.4
    if len(pts) == 2:
        k = math.log(pts[0][1] / pts[1][1]) / math.log(pts[0][0] / pts[1][0])
        if not -2 < k < -0.1:
            k = -0.4
    return pts[0][0] * (goal / pts[0][1]) ** (1 / k)


def size(ctx, d, guard):
    """Search the length of the starving gates, then the number of stages when that is not enough."""
    goal, wire = ctx.targets["f_mhz"] * guard.get("corr", 1), guard.get("wire", {})
    p, tried, rows = dict(guard.get("params", ctx.start)), {}, []
    lmin = ctx.pdk.l_min
    while STAGES[0] <= p["stages"] <= STAGES[1]:
        seen, ls, move = {}, p["ls"], 0
        for _ in range(8):
            ls = min(max(round(round(ls / STEP) * STEP, 3), lmin), L_MAX)
            if ls in seen:
                break
            f = _model(ctx, d, dict(p, ls=ls), wire)
            if f is None:
                ctx.log(
                    "  sizing: no steady oscillation measured at", dict(stages=p["stages"], ls=ls)
                )
                return None, guard, rows
            seen[ls] = f
            row = dict(stages=p["stages"], ls=ls, model_mhz=round(f, 1), goal_mhz=round(goal, 1))
            rows.append(row)
            ctx.log("  sizing", row)
            if abs(f / goal - 1) < 0.004:
                break
            if (ls == lmin and f < goal) or (ls == L_MAX and f > goal):
                move = -2 if f < goal else 2
                break
            ls = _next_length(seen, goal)
        best = min(seen.items(), key=lambda kv: abs(kv[1] / goal - 1))
        tried[p["stages"]] = best
        if not move or p["stages"] + move in tried:
            p = dict(p, ls=best[0])
            return p, dict(guard, params=p), rows
        p["stages"] += move
        p["ls"] = 0.5
    return None, guard, rows


def learn(ctx, guard, h):
    """Feed back the extracted wire capacitance, and what it does not explain (resistance, coupling)."""
    f = h["after_layout"].get("f_mhz")
    if not f:
        return guard
    model = _model(ctx, h["folder"] / "learn", h["params"], h["wire_ff"])
    return dict(guard, wire=h["wire_ff"], corr=model / f if model else guard.get("corr", 1))


CIRCUIT = Circuit(
    name="ring_vco",
    layout="ring",
    targets=dict(f_mhz="frequency", f_tol="relative tolerance of the frequency"),
    conditions=dict(vctl_v="control voltage", load_ff="load at the output"),
    start=dict(stages=5, wn=1.0, wp=2.5, ls=0.5, li=0.15, wbn=1.0, wbp=2.5),
    topology=topology,
    size=size,
    learn=learn,
    bench=_bench.bench,
    sweep=_bench.sweep,
)
