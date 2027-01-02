"""Grid sizing: simulate every candidate, keep those that meet the tightened target, take the smallest gate area.

With judged corners the feasible candidates are simulated again at each of them before one is chosen.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

FAST = ("tt", "ss", "ff")


def quick_corner(point):
    """Corner name that loads only the transistor models where that is possible."""
    c = point["corner"]
    return c + "_fast" if c in FAST else c


def gate_area(ckt):
    return sum(d["w"] * d["l"] * d["nf"] for d in ckt["devs"])


def size_on_grid(ctx, d, guard, candidates, quick, accept):
    """candidates(ctx, guard) yields parameters; quick(...) measures; accept(ctx, q, p, guard, at_corner) judges."""
    d.mkdir(parents=True, exist_ok=True)

    def measure(tag, net, point):
        try:
            return quick(ctx, d, tag, net, point), None
        except (RuntimeError, ValueError) as e:  # a size that cannot be simulated is infeasible
            return None, str(e)[:160]

    def one(ip):
        i, p = ip
        net = d / f"c{i}.spice"
        net.write_text(ctx.netlist(p, guard.get("wire")))
        q, why = measure(f"q{i}", net, ctx.point)
        row = dict(params=p, area=round(gate_area(ctx.build(p)), 2), quick=q)
        row["ok"] = bool(q and accept(ctx, q, p, guard, False))
        return dict(row, why=why) if why else row

    def corners(row_net):
        row, net = row_net
        row["corners"] = {}
        for c in ctx.judged:
            q, why = measure(f"{net.stem}_{c['name']}", net, c)
            row["corners"][c["name"]] = q
            if why:
                row["why"] = f"corner {c['name']}: {why}"
            if not (q and accept(ctx, q, row["params"], guard, True)):
                row["ok"] = False
                return

    with ThreadPoolExecutor(ctx.jobs) as ex:
        rows = list(ex.map(one, enumerate(candidates(ctx, guard))))
        nominal = sum(r["ok"] for r in rows)
        if ctx.judged:
            nets = [(r, d / f"c{i}.spice") for i, r in enumerate(rows) if r["ok"]]
            list(ex.map(corners, nets))
    good = sorted((r for r in rows if r["ok"]), key=lambda r: r["area"])
    text = f"  sizing: {nominal} of {len(rows)} sizes feasible at the standard condition"
    ctx.log(text + (f", {len(good)} also at the judged corners" if ctx.judged else ""))
    lost = [r["why"] for r in rows if "why" in r]
    if lost:  # a size that was never measured must not pass for a size that missed
        ctx.log(
            f"  sizing: {len(lost)} of {len(rows)} sizes could not be simulated, first: {lost[0]}"
        )
    return good, rows
