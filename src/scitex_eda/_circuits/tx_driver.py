"""Current-mode transmit driver: topology and sizing."""

from __future__ import annotations

import itertools

import numpy as np

from .._bench import tx_driver as _bench
from .._bench._common import dut, pwl, tran
from ._base import Circuit
from ._devices import inv, m
from ._grid import quick_corner, size_on_grid


def topology(p, lmin):
    """Current-mode (open drain) differential driver: 2-stage CMOS predriver per side, NMOS pair, mirrored tail.

    Load is outside: 50 ohm to vdd and a capacitor per side. Reference current enters at iref.
    """
    devs = []
    for x, y in (
        ("p", "n"),
        ("n", "p"),
    ):  # inp high -> outp high: inp drives (2 inversions) the gate on the outn side
        devs += inv(f"1{x}", f"in{x}", f"a{x}", p["nf1"], p["nf1"], lmin)
        devs += inv(f"2{x}", f"a{x}", f"g{x}", p["nf2"], p["nf2"], lmin)
        devs.append(m(f"sw{x}", "n", f"out{y}", f"g{x}", "tail", p["wsw"], lmin, p["nfsw"]))
    devs.append(m("mt", "n", "tail", "iref", "vss", p["wt"], p["lt"], p["nft"]))
    devs.append(m("mr", "n", "iref", "iref", "vss", p["wt"], p["lt"], p["nfr"]))
    pairs = [(f"{k}p", f"{k}n") for k in ("n1", "p1", "n2", "p2", "sw")]
    return dict(
        name="tx_driver",
        ports=["inp", "inn", "outp", "outn", "iref", "vdd", "vss"],
        devs=devs,
        pairs=pairs,
        netpairs=[("inp", "inn"), ("ap", "an"), ("gp", "gn"), ("outp", "outn")],
        netw=dict(tail=1.6, outp=1.2, outn=1.2, gp=0.5, gn=0.5),
        rail_w=1.2,
        fault_net="gp",
    )


def _candidates(ctx, guard):
    s, t, c = ctx.start, ctx.targets, ctx.conditions
    ideal = t["swing_mv"] * 1e3 / c["load_ohm_to_vdd"] / c["iref_ua"] * s["nfr"]
    mid = 2 * round(ideal * guard.get("swing", 1) / 2)
    if not ctx.judged:
        grid = itertools.product(range(mid - 4, mid + 13, 2), (8, 12, 16, 24, 32), (4, 6, 8))
        for nft, nfsw, nf2 in grid:
            yield dict(s, nft=nft, nfsw=nfsw, nf2=nf2)
        return
    # Corners cost headroom: wider switches, and mirrors wider or longer by the same factor.
    grid = itertools.product(
        range(mid - 4, mid + 9, 2), (16, 24, 32, 48), (6, 8, 12), (0.3, 0.5), (1, 2)
    )
    for nft, nfsw, nf2, lt, k in grid:
        yield dict(s, nft=nft * k, nfr=s["nfr"] * k, nfsw=nfsw, nf2=nf2, lt=lt)


def _quick(ctx, d, tag, net, point):
    """Settled swing and one isolated bit. Not the final bench."""
    ui, vdd, c = 1e-9 / ctx.targets["rate_gbps"], point["vdd_v"], ctx.conditions

    def pts(a):
        flip = [(3 * ui + 5e-11, vdd - a), (4 * ui, vdd - a)]
        return [(0, a), (3 * ui, a), *flip, (4 * ui + 5e-11, a), (6 * ui, a)]

    body = f"""{dut(net, "tx_driver")}
Vdd vdd 0 {vdd}
Iref vdd iref {c["iref_ua"]}u
{pwl("Vp", "inp", pts(vdd))}
{pwl("Vn", "inn", pts(0))}
R1 vdd outp {c["load_ohm_to_vdd"]}
R2 vdd outn {c["load_ohm_to_vdd"]}
C1 outp 0 {c["load_pf"]}p
C2 outn 0 {c["load_pf"]}p
{tran(5 * ui, ui / 100, ["v(outp)", "v(outn)"])}"""
    t, p, n = ctx.sim.run(d, tag, body, quick_corner(point), point["temp_c"])
    v = p - n
    dc = float(np.interp(2.9 * ui, t, v))  # differential level = single-ended swing
    if dc <= 0:
        return dict(swing_mv=dc * 1e3, pulse_ratio=0.0, early_ratio=0.0)
    pulse = -float(v[(t > 3.2 * ui) & (t < 4.2 * ui)].min())
    edge = -float(np.interp(3.45 * ui, t, v))
    return dict(swing_mv=dc * 1e3, pulse_ratio=pulse / dc, early_ratio=edge / dc)


def _accept(ctx, q, p, guard, at_corner):
    off = abs(q["swing_mv"] / (ctx.targets["swing_mv"] * guard.get("swing", 1)) - 1)
    if at_corner:
        return off < 0.7 * ctx.targets["swing_tol"] and q["pulse_ratio"] > 0.95
    return off < 0.03 and q["pulse_ratio"] > 0.97 and q["early_ratio"] > 0.95


def size(ctx, d, guard):
    good, rows = size_on_grid(ctx, d, guard, _candidates, _quick, _accept)
    return (good[0]["params"] if good else None), guard, rows


def learn(ctx, guard, h):
    """Raise the aim before layout by what the wiring cost. With corners: centre slow and fast on the target."""
    g, aim = dict(guard, wire=h["wire_ff"]), ctx.targets["swing_mv"]
    seen = [h["corners"][c["name"]].get("swing_mv") for c in ctx.judged if h.get("corners")]
    if seen and all(seen):
        measured = (min(seen) + max(seen)) / 2
    else:
        measured = h["after_layout"].get("swing_mv")
    if measured:
        g["swing"] = round(g.get("swing", 1) * aim / measured, 4)
    return g


CIRCUIT = Circuit(
    name="tx_driver",
    layout="mos_rows",
    targets=dict(
        rate_gbps="bit rate",
        swing_mv="single-ended swing at the load",
        swing_tol="relative tolerance of the swing",
        eye_height_min_mv="differential eye height",
        eye_width_min_ui="eye width in unit intervals",
    ),
    conditions=dict(
        load_ohm_to_vdd="load resistor to the supply",
        load_pf="load capacitor per side",
        in_rise_ps="input edge",
        iref_ua="reference current",
    ),
    start=dict(nf1=2, nf2=6, wsw=3.0, nfsw=16, wt=3.0, lt=0.3, nft=32, nfr=2),
    topology=topology,
    size=size,
    learn=learn,
    bench=_bench.bench,
)
