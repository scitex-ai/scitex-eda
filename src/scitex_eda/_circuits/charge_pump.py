"""Source-switched charge pump: topology and sizing."""

from __future__ import annotations

import itertools

import numpy as np

from .._bench import charge_pump as _bench
from .._bench._common import control, dut
from ._base import Circuit
from ._devices import m
from ._grid import quick_corner, size_on_grid

LEGS = ("r", "m", "o", "b")
MIN_DRAWS = 20  # fewer random draws say too little about a share
SHARES = ("i_tol", "mismatch_max", "pulse_charge_max", "mismatch_yield_min")
WIDE_UM = 2.8  # stays below 3 um, where metal 2 needs more spacing


def topology(p, lmin):
    """Source-switched charge pump. dn high sinks current, upb low sources current. iref enters a diode NMOS.

    cascode = False: plain mirrors. True: wide-swing cascodes on both sides (extra bias branches).
    "n": on the NMOS side only, for supplies that leave the PMOS side no headroom.
    The switches in the reference branches are always on, so they drop the same voltage as the real ones.
    """
    un, up_ = (p["wn"], p["ln"]), (p["wp"], p["lp"])
    k, s = p["nf"], p["nfs"]  # fingers of the output mirrors, switch fingers
    cn, cp = bool(p["cascode"]), p["cascode"] is True  # "n": cascode on the NMOS side only
    kp = p["nfp"] or k  # fingers of the PMOS mirrors, 0 = same as the NMOS mirrors
    swn, swp = p["wsn"], p["wsp"]
    d = []

    def leg_n(tag, out, gate, on="vdd", q=1):
        """switch - mirror - (cascode) from vss up to out"""
        d.append(m(f"sn{tag}", "n", f"y{tag}", on, "vss", swn, lmin, s * q))
        d.append(m(f"mn{tag}", "n", f"z{tag}" if cn else out, gate, f"y{tag}", *un, k * q))
        if cn:
            d.append(m(f"cn{tag}", "n", out, "vcn", f"z{tag}", p["wcn"], p["lc"], p["nfc"] * q))

    def leg_p(tag, out, gate, on="vss", q=1):
        d.append(m(f"sp{tag}", "p", f"v{tag}", on, "vdd", swp, lmin, s * q))
        d.append(m(f"mp{tag}", "p", f"w{tag}" if cp else out, gate, f"v{tag}", *up_, kp * q))
        if cp:
            d.append(m(f"cp{tag}", "p", out, "vcp", f"w{tag}", p["wcp"], p["lc"], p["nfc"] * q))

    leg_n("r", "iref", "iref")  # NMOS reference (diode through the cascode)
    leg_n("m", "vbp", "iref")  # copies iref into the PMOS reference
    leg_p("r", "vbp", "vbp")
    leg_n("o", "out", "iref", on="dn", q=p["ratio"])
    leg_p("o", "out", "vbp", on="upb", q=p["ratio"])
    if cn:  # cascode bias: long diode devices, each fed by its own copy
        leg_p("b", "vcn", "vbp")
        d.append(m("bn", "n", "vcn", "vcn", "vss", p["wbn"], p["lbn"], 2))
    if cp:
        leg_n("b", "vcp", "iref")
        d.append(m("bp", "p", "vcp", "vcp", "vdd", p["wbp"], p["lbp"], 2))
    wide = {}
    if (
        cn and not cp
    ):  # long mirrors: 1 mV along a narrow source wire already costs 2 % of the current
        nets = {x["s"] for x in d} | {x["d"] for x in d}
        wide = dict(
            netw={n: WIDE_UM for n in sorted(nets) if n[0] in "vy" and n[1:] in LEGS}, rail_w=2.0
        )
    return dict(
        name="charge_pump",
        ports=["iref", "upb", "dn", "out", "vdd", "vss"],
        devs=d,
        fault_net="out",
        **wide,
    )


def _candidates(ctx, guard):
    s = dict(ctx.start, ratio=max(1, round(ctx.targets["i_ua"] / ctx.conditions["iref_ua"])))
    if not ctx.judged:
        grid = itertools.product(
            (False, True), (2.0, 4.0), (0.5, 1.0, 2.0), (0.5, 1.0), (0.5, 1.0, 2.0)
        )
        for c, w, ln, lp, bias in grid:
            if not c and bias != 1.0:
                continue
            wp = 2.5 * w if w < 3 else 8.0
            sizes = dict(wn=w, wp=wp, ln=ln, lp=lp, wcn=w, wcp=wp, wbn=bias, wbp=2 * bias)
            yield dict(s, cascode=c, **sizes)
        return
    # At a low supply the PMOS side has no room for a cascode: wide, long mirrors and strong switches instead.
    grid = itertools.product(
        (2.0, 4.0), (0.5, 1.0), (1.0, 2.0, 4.0), (16, 32, 64), (8, 16), (0.5, 1.0)
    )
    for wn, ln, lp, nfp, nfs, bias in grid:
        sizes = dict(wn=wn, wcn=wn, ln=ln, wp=8.0, lp=lp, nfp=nfp, nfs=nfs, wbn=bias)
        yield dict(s, cascode="n", **sizes)


def _quick(ctx, d, tag, net, point):
    """Both currents at a few output voltages. Not the final bench."""
    cur, t, vdd = [], ctx.targets, point["vdd_v"]
    for st, u in (("u", 0), ("d", vdd)):
        body = f"""{dut(net, "charge_pump")}
Vdd vdd 0 {vdd}
Iref vdd iref {ctx.conditions["iref_ua"]}u
Vu upb 0 {u}
Vd dn 0 {u}
Vo out 0 0.9
.dc Vo {t["v_lo_v"]} {t["v_hi_v"]} 0.25
{control(["i(vo)"])}"""
        i = ctx.sim.run(d, tag + st, body, quick_corner(point), point["temp_c"])[1]
        cur.append(np.abs(i) * 1e6)
    a, b = cur
    return dict(
        mismatch=float(np.abs((a - b) / ((a + b) / 2)).max()),
        i_err=float(max(np.abs(x / t["i_ua"] - 1).max() for x in cur)),
    )


def _accept(ctx, q, p, guard, at_corner):
    t = ctx.targets
    room = 0.9 * guard.get("mismatch", 1) * t["mismatch_max"] - guard.get("wire_loss", 0)
    ok = q["mismatch"] < room
    return ok and q["i_err"] < 0.8 * t["i_tol"]


def size(ctx, d, guard):
    good, rows = size_on_grid(ctx, d, guard, _candidates, _quick, _accept)
    return (good[0]["params"] if good else None), guard, rows


def learn(ctx, guard, h):
    """What the layout added to the mismatch is subtracted from the limit. Without such a loss the limit shrinks."""
    before, after = (h[k].get("mismatch_pct") for k in ("before_layout", "after_layout"))
    new = dict(guard, wire=h["wire_ff"])
    if before is None or after is None:  # not computed: it says nothing about the size
        return new
    if after > before and after > 95 * ctx.targets["mismatch_max"]:
        return dict(new, wire_loss=max(guard.get("wire_loss", 0), (after - before) / 100))
    corners = h.get("corners") or {}
    seen = [
        after,
        *(corners[c["name"]].get("mismatch_pct") or 0 for c in ctx.judged if c["name"] in corners),
    ]
    step = min(0.9, 95 * ctx.targets["mismatch_max"] / max(seen)) if max(seen) else 0.9
    return dict(new, mismatch=guard.get("mismatch", 1) * step)


def verify(ctx, d, net, guard):
    """Random device mismatch of the extracted netlist, only when the requirements ask for it."""
    if "mismatch_yield_min" not in ctx.targets:
        return dict(checks=[]), guard
    d.mkdir(parents=True, exist_ok=True)
    values = _bench.measure_random(
        ctx.sim, d, net, ctx.targets, ctx.conditions, ctx.point,
        runs=ctx.search.get("mismatch_runs", 40), jobs=ctx.jobs,
    )  # fmt: skip
    return values, guard


def problems(data):
    """Values with which the bench would judge nothing, or something else than asked."""
    t, cond, p = data["targets"], data["conditions"], []
    for k in SHARES:
        if t.get(k, 0) > 1:
            p.append(f"targets: {k!r} is a share and must be at most 1 (0.1 = 10 %)")
    judged = [cond, *(c for c in data["corners"] if c["judge"] == "target")]
    vdd = min(c["vdd_v"] for c in judged)
    if not 0 <= t["v_lo_v"] < t["v_hi_v"] <= vdd:
        p.append(
            f"targets: the range needs 0 <= v_lo_v < v_hi_v <= {vdd:g} V, the lowest judged supply"
        )
    if not 0 < cond["pulse_ns"] < cond["period_ns"] - 0.1:
        p.append("conditions: 'pulse_ns' with its edges (0.1 ns) must fit into 'period_ns'")
    if "mismatch_yield_min" in t:
        if data.get("search", {}).get("mismatch_runs", 40) < MIN_DRAWS:
            p.append(f"search: 'mismatch_yield_min' needs mismatch_runs of at least {MIN_DRAWS}")
        if cond["corner"] != "tt":
            p.append("targets: 'mismatch_yield_min' can be judged at the standard corner tt only")
    return p


CIRCUIT = Circuit(
    name="charge_pump",
    layout="mos_rows",
    targets=dict(
        i_ua="output current",
        i_tol="relative tolerance of both currents",
        v_lo_v="lower end of the output range",
        v_hi_v="upper end of the output range",
        mismatch_max="largest relative difference of UP and DOWN current",
    ),
    optional_targets=dict(
        startup_us="longest time from the end of the supply and reference ramps to steady currents",
        pulse_charge_max="largest charge left when UP and DOWN pulse together, as part of one pulse",
        mismatch_yield_min="smallest share of random device draws within mismatch_max",
    ),
    problems=problems,
    conditions=dict(
        pulse_ns="pulse width of the charge test",
        period_ns="pulse period of the charge test",
        iref_ua="reference current",
    ),
    start=dict(
        cascode=False,
        wn=2.0,
        ln=0.5,
        wp=5.0,
        lp=0.5,
        nf=4,
        nfp=0,
        nfs=4,
        wsn=2.0,
        wsp=4.0,
        wcn=2.0,
        wcp=5.0,
        lc=0.3,
        nfc=4,
        wbn=1.0,
        lbn=1.0,
        wbp=2.0,
        lbp=1.0,
        ratio=1,
    ),  # fmt: skip
    topology=topology,
    size=size,
    learn=learn,
    bench=_bench.bench,
    verify=verify,
)
