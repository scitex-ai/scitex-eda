"""Clocked receive slicer (StrongARM comparator with latch): topology and sizing."""

from __future__ import annotations

import itertools
import math

import numpy as np

from .._bench import rx_slicer as _bench
from .._bench._common import dut, pwl, tran
from ._base import Circuit
from ._devices import inv, m
from ._grid import quick_corner, size_on_grid

PRECHECKS = 5


def topology(p, lmin):
    """StrongARM comparator + NAND SR latch. clk high = decide, low = reset."""
    devs = [m("mclk", "n", "tail", "clk", "vss", p["wclk"], lmin, p["nfclk"])]
    for a, b in (
        ("p", "n"),
        ("n", "p"),
    ):  # inp high pulls x_p/s_n low first -> s_n = 0 -> q = 1
        devs += [
            m(f"in{a}", "n", f"x{a}", f"in{a}", "tail", p["win"], p["lin"], p["nfin"]),
            m(f"cn{a}", "n", f"s{b}", f"s{a}", f"x{a}", p["wcn"], lmin, p["nfcn"]),
            m(f"cp{a}", "p", f"s{b}", f"s{a}", "vdd", p["wcp"], lmin, p["nfcp"]),
            m(f"rs{a}", "p", f"s{b}", "clk", "vdd", p["wrs"], lmin, 2),
            m(f"rx{a}", "p", f"x{a}", "clk", "vdd", p["wrs"], lmin, 2),
        ]
    if not p["buffer"]:
        # NAND SR latch directly on the comparator nodes: q = nand(sn, qb), qb = nand(sp, q)
        for tag, x, o, fb in (("a", "sn", "q", "qb"), ("b", "sp", "qb", "q")):
            devs += [
                m(f"l1{tag}", "n", o, x, f"m{tag}", p["wln"], lmin, 2),
                m(f"l2{tag}", "n", f"m{tag}", fb, "vss", p["wln"], lmin, 2),
                m(f"l3{tag}", "p", o, x, "vdd", p["wlp"], lmin, 2),
                m(f"l4{tag}", "p", o, fb, "vdd", p["wlp"], lmin, 2),
            ]
        lat = [(f"l{i}a", f"l{i}b") for i in (1, 2, 3, 4)]
        latnets = [("ma", "mb")]
    else:
        # inverters isolate the comparator from the latch state; NOR latch: qb = nor(ra, q), q = nor(rb, qb)
        for tag, x, o, fb in (("a", "sn", "qb", "q"), ("b", "sp", "q", "qb")):
            devs += inv(f"i{tag}", x, f"r{tag}", p["nfb"], p["nfb"], lmin, wn=0.8, wp=1.6)
            devs += [
                m(f"l1{tag}", "n", o, f"r{tag}", "vss", p["wln"], lmin, 2),
                m(f"l2{tag}", "n", o, fb, "vss", p["wln"], lmin, 2),
                m(f"l3{tag}", "p", f"m{tag}", fb, "vdd", 2 * p["wlp"], lmin, 2),
                m(f"l4{tag}", "p", o, f"r{tag}", f"m{tag}", 2 * p["wlp"], lmin, 2),
            ]
        lat = [(f"{k}a", f"{k}b") for k in ("ni", "pi", "l1", "l2", "l3", "l4")]
        latnets = [("ma", "mb"), ("ra", "rb")]
    pairs = [(f"{k}p", f"{k}n") for k in ("in", "cn", "cp", "rs", "rx")] + lat
    return dict(
        name="rx_slicer",
        ports=["inp", "inn", "clk", "q", "qb", "vdd", "vss"],
        devs=devs,
        pairs=pairs,
        netpairs=[
            ("inp", "inn"),
            ("sn", "sp"),
            ("xp", "xn"),
            ("q", "qb"),
        ]
        + latnets,
        thin_straps=True,
        weight=dict(sn=5, sp=5, xp=3, xn=3, q=3, qb=3, ra=3, rb=3),
        fault_net="sn",
    )


def _candidates(ctx, guard):
    pair = ((1.5, 8), (2.0, 8), (3.0, 8), (4.0, 8), (4.0, 12), (4.0, 16))
    clock = ((4.0, 4), (4.0, 8)) if not ctx.judged else ((4.0, 8), (4.0, 16))
    cross = ((3.0, 2), (3.0, 4), (4.0, 4), (4.0, 6))
    for buf, (win, nfin), (wclk, nfclk), (wcc, nfc), wl, nfb in itertools.product(
        (False, True), pair, clock, cross, (1.0, 1.5), (4, 6)
    ):
        if not buf and (nfb != 4 or wl != 1.0 or nfc != 2):
            continue
        yield dict(
            ctx.start, buffer=buf, win=win, nfin=nfin, wclk=wclk, nfclk=nfclk,
            wcn=wcc, wcp=wcc, nfcn=nfc, nfcp=nfc, wrs=max(1.0, wcc * nfc / 4),
            wln=wl, wlp=2 * wl, nfb=nfb,
        )  # fmt: skip


def _quick(ctx, d, tag, net, point):
    """Decision delay for a small input after a big one. Half of the specified input is applied, as margin."""
    ui, s = 1e-9 / ctx.targets["rate_gbps"], ctx.targets["vin_min_mv"] * 1e-3
    vdd, vcm, load = point["vdd_v"], ctx.conditions["vcm_v"], ctx.conditions["load_ff"]

    def x(k):
        return [(0, vcm + k * 0.15), (2 * ui, vcm + k * 0.15), (2.1 * ui, vcm - k * s / 4)]

    body = f"""{dut(net, "rx_slicer")}
Vdd vdd 0 {vdd}
Vck clk 0 pulse(0 {vdd} {0.5 * ui:g} 50p 50p {0.5 * ui - 5e-11:g} {ui:g})
{pwl("Vp", "inp", x(1))}
{pwl("Vn", "inn", x(-1))}
C1 q 0 {load}f
C2 qb 0 {load}f
{tran(3.5 * ui, ui / 200, ["v(q)", "v(qb)"])}"""
    t, q, qb = ctx.sim.run(d, tag, body, quick_corner(point), point["temp_c"])
    v = q - qb
    m = (t > 2.5 * ui) & (v < 0)
    ok = np.interp(2.4 * ui, t, v) > 1.0 and m.any()
    return dict(delay_ps=float((t[m][0] - 2.5 * ui) * 1e12) if ok else None)


def estimate_sigma(p, pdk):
    """Offset sigma in mV from gate areas. For sizing only; the verdict uses mismatch simulations."""
    a_in, a_latch = p["win"] * p["nfin"] * p["lin"], p["wcn"] * p["nfcn"] * pdk.l_min
    return math.sqrt(2) * pdk.avt_mv_um * math.sqrt(1 / a_in + 0.8 / a_latch)


def _accept(ctx, q, p, guard, at_corner):
    if q["delay_ps"] is None:
        return False
    t = ctx.targets
    fast = q["delay_ps"] < 0.95 * guard.get("delay", 1) * t["delay_max_ps"]
    limit = 0.92 * t["sigma_offset_max_mv"] * guard.get("sigma", 1)
    return fast and estimate_sigma(p, ctx.pdk) < limit


def size(ctx, d, guard):
    """Grid, then mismatch simulations of the chosen size before layout; the next size if it misses.

    A size is only accepted when every draw was computed and lies inside the offset ramp. A size with
    missing draws is left out: it neither passes nor says anything about the other sizes.
    """
    if not guard and ctx.search.get("wire_guess_ff"):
        # typical wire capacitance of earlier layouts, and the delay margin they needed: saves a round
        guard = dict(wire=dict(ctx.search["wire_guess_ff"]), delay=0.93)
    good, rows = size_on_grid(ctx, d, guard, _candidates, _quick, _accept)
    limit = ctx.targets["sigma_offset_max_mv"]
    for k in range(PRECHECKS):
        if not good:
            return None, guard, rows
        p = good[0]["params"]
        net = d.parent / f"precheck{k}.spice"
        net.write_text(ctx.netlist(p, guard.get("wire")))
        mc = _mismatch(ctx, d.parent / f"precheck{k}", net)
        sigma = mc["sigma_mv"]
        ctx.log("  offset sigma before layout", sigma, "mV")
        if why := mc["checks"][0].get("not_computed"):
            good.pop(0)["why"] = why
            ctx.log("  sizing:", why)
            continue
        if sigma and not mc["outside_ramp"] and sigma * guard.get("sigma_ratio", 1) <= 0.95 * limit:
            return p, dict(guard, sigma_pre=sigma), rows
        guard = dict(guard, sigma=0.97 * estimate_sigma(p, ctx.pdk) / (0.92 * limit))
        good = [r for r in good if _accept(ctx, r["quick"], r["params"], guard, False)]
    return None, guard, rows


def _mismatch(ctx, d, net):
    return _bench.measure_mismatch(
        ctx.sim, d, net, ctx.targets, ctx.conditions, ctx.point,
        runs=ctx.search.get("mismatch_runs", 40), jobs=ctx.jobs,
    )  # fmt: skip


def verify(ctx, d, net, guard):
    """Mismatch of the extracted netlist belongs to the target."""
    mc = _mismatch(ctx, d, net)
    missed = any(not c["met"] and not c.get("not_computed") for c in mc["checks"])
    if missed and mc["sigma_mv"] and guard.get("sigma_pre"):
        guard = dict(guard, sigma_ratio=mc["sigma_mv"] / guard["sigma_pre"])
    return mc, guard


def learn(ctx, guard, h):
    if h.get("verify") and not all(c["met"] for c in h["verify"]["checks"]):
        return guard  # verify() has already raised the demand on sigma
    g = dict(guard, wire=h["wire_ff"])
    seen = [h["after_layout"], *(h["corners"][c["name"]] for c in ctx.judged if h.get("corners"))]
    delays, limit = [x.get("delay_max_ps") for x in seen], ctx.targets["delay_max_ps"]
    if None in delays:
        g["delay"] = g.get("delay", 1) * 0.92
    elif max(delays) > limit and "wire" in guard:
        g["delay"] = g.get("delay", 1) * max(0.92, 0.95 * limit / max(delays))
    return g


CIRCUIT = Circuit(
    name="rx_slicer",
    layout="mos_rows",
    targets=dict(
        rate_gbps="bit rate",
        vin_min_mv="smallest differential input that must be decided correctly",
        delay_max_ps="longest clock-to-output delay",
        sys_offset_max_mv="largest offset without mismatch",
        sigma_offset_max_mv="largest standard deviation of the offset",
    ),
    conditions=dict(
        vcm_v="input common mode",
        load_ff="load per output",
        clk_rise_ps="clock edge",
    ),
    start=dict(
        buffer=True,
        nfb=2,
        wclk=2.0,
        nfclk=4,
        win=2.0,
        lin=0.15,
        nfin=4,
        wcn=2.0,
        nfcn=2,
        wcp=2.0,
        nfcp=2,
        wrs=1.0,
        wln=1.0,
        wlp=2.0,
    ),  # fmt: skip
    topology=topology,
    size=size,
    learn=learn,
    bench=_bench.bench,
    verify=verify,
)
