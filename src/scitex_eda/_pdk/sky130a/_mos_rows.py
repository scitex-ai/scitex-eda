"""General transistor-level layout generator for SKY130: device list in, Magic paint script out.

Nothing here knows which circuit it draws. Input = list of MOS devices (d, g, s, type, w per finger, l, fingers),
optional symmetric pairs, optional wire widths. Steps:
  place : NMOS row and PMOS row; order found by a seeded swap search on wire length (mirrored if pairs are given)
  route : m1 vertical (source/drain straps, gate stubs), m2 horizontal tracks, m3 vertical trunks
Fixed style (NOT general): one NMOS row and one PMOS row, bulk = vss/vdd, no diffusion sharing between devices,
no resistors/capacitors, no guard rings, no common-centroid interleaving.
"""

import random

GRID = 0.005
C = 0.17  # licon / mcon
GC = 0.10  # gate edge to source/drain contact edge
GAP = 0.60  # diffusion to diffusion between devices
M1W, M1S = 0.26, 0.14
M2W, M2S = 0.32, 0.16
M3W, M3S = 0.34, 0.32
RAILS = {"n": "vss", "p": "vdd"}


def r3(v):
    return round(round(v / GRID) * GRID, 3)


def even(v):
    """Snap a length so that its half is on grid."""
    return round(round(v / (2 * GRID)) * 2 * GRID, 3)


def unit_width(l, nf):
    return nf * l + (nf + 1) * C + 2 * nf * GC + 2 * GC


class Unit:
    """One contiguous multi-finger strip. rev = drawn mirrored."""

    def __init__(self, dev, nf, rev=False):
        self.dev, self.nf, self.rev = dev, nf, rev
        self.width = unit_width(dev["l"], nf)
        self.x = 0.0  # left edge

    def sd(self):
        """(net, x centre) of each source/drain strap."""
        n = [self.dev["s"] if i % 2 == 0 else self.dev["d"] for i in range(self.nf + 1)]
        if self.rev:
            n = n[::-1]
        p = self.dev["l"] + C + 2 * GC
        return [(k, self.x + GC + C / 2 + i * p) for i, k in enumerate(n)]

    def gates(self):
        p = self.dev["l"] + C + 2 * GC
        return [self.x + GC + C + GC + i * p for i in range(self.nf)]

    @property
    def xc(self):
        return self.x + self.width / 2


def place(ckt, seed=1, tries=4000):
    """Return {row: [Unit]} with x set, centred on x = 0."""
    pairs = ckt.get("pairs", [])
    mate = {a: b for a, b in pairs}
    second = {b for _, b in pairs}
    byname = {d["name"]: d for d in ckt["devs"]}
    sym = bool(pairs)
    items = {"n": [], "p": []}
    for d in ckt["devs"]:
        if d["name"] not in second:
            items[d["t"]].append(d["name"])

    def build(order):
        rows = {}
        for t, names in order.items():
            if sym:
                left, right = [], []
                for nm in names:  # from the centre outwards
                    d = byname[nm]
                    if nm in mate:
                        right.append(Unit(d, d["nf"]))
                        left.append(Unit(byname[mate[nm]], d["nf"], True))
                    else:
                        assert d["nf"] % 2 == 0, f"{nm}: self-symmetric device needs even fingers"
                        right.append(Unit(d, d["nf"] // 2))
                        left.append(Unit(d, d["nf"] // 2, True))
                x = 0.5  # room for a crossover at the axis
                for a, b in zip(right, left):
                    a.x, b.x = x, -x - b.width
                    x += a.width + GAP
                rows[t] = left[::-1] + right
            else:
                us = [Unit(byname[nm], byname[nm]["nf"]) for nm in names]
                x = -even(sum(u.width for u in us) + GAP * (len(us) - 1)) / 2
                for u in us:
                    u.x = r3(x)
                    x = u.x + u.width + GAP
                rows[t] = us
        return rows

    weight = ckt.get("weight", {})  # nets that must stay short

    def cost(rows):
        ext = {}
        for us in rows.values():
            for u in us:
                for n, x in u.sd() + [(u.dev["g"], u.xc)]:
                    a = ext.setdefault(n, [x, x])
                    a[0], a[1] = min(a[0], x), max(a[1], x)
        total = sum(
            (b - a) * (0.1 if n in ("vdd", "vss") else weight.get(n, 1.0))
            for n, (a, b) in ext.items()
        )
        # Python 3.12 changed how sum() rounds floats. Without this, ties between placements are
        # broken differently and the same requirement gives another layout on another Python.
        return round(total, 6)

    rng = random.Random(seed)
    best = {t: v[:] for t, v in items.items()}
    cb = cost(build(best))
    for start in range(4):
        cur = {t: v[:] for t, v in items.items()}
        if start:
            for v in cur.values():
                rng.shuffle(v)
        cc = cost(build(cur))
        for _ in range(tries // 4):
            t = rng.choice([k for k, v in cur.items() if len(v) > 1] or ["n"])
            if len(cur[t]) < 2:
                break
            i, j = rng.sample(range(len(cur[t])), 2)
            new = {k: v[:] for k, v in cur.items()}
            new[t].insert(j, new[t].pop(i))
            cn = cost(build(new))
            if cn <= cc:
                cur, cc = new, cn
        if cc < cb - 1e-9:
            best, cb = cur, cc
    return build(best), cb


def generate(ckt, fault=None):
    """Return (Magic commands, info). fault = 'narrow' | 'open' | 'short' plants a deliberate error."""
    rows, wl = place(ckt)
    netw = ckt.get("netw", {})
    sym = {}
    for a, b in ckt.get("netpairs", []):
        sym[a], sym[b] = b, a
    T = []

    def paint(layer, x0, y0, x1, y1):
        assert x1 > x0 and y1 > y0, (layer, x0, y0, x1, y1)
        T.append(f"box {r3(x0)}um {r3(y0)}um {r3(x1)}um {r3(y1)}um; paint {layer}")

    def w2(n):
        return max(M2W, netw.get(n, 0))

    def w3(n):
        return max(M3W, netw.get(n, 0))

    # ---- terminals per region. Regions bottom to top: rail_n, sd_n, g_n, g_p, sd_p, rail_p
    order = ["rail_n", "sd_n", "g_n", "g_p", "sd_p", "rail_p"]
    term = {r: {} for r in order}
    for t, us in rows.items():
        for u in us:
            for n, x in u.sd():
                if n != RAILS[t]:
                    term[f"sd_{t}"].setdefault(n, []).append(x)
            term[f"g_{t}"].setdefault(u.dev["g"], []).append(u.xc)
    xl = min(u.x for us in rows.values() for u in us) - 0.2
    xr = max(u.x + u.width for us in rows.values() for u in us) + 0.2
    for t, n in RAILS.items():
        if any(n in term[r] for r in order if not r.startswith("rail")):
            term[f"rail_{t}"][n] = [xl, xr]
    single = {}
    for r in order:
        for n, xs in term[r].items():
            single.setdefault(n, []).append(order.index(r))

    # ---- m3 trunks: nets that live in more than one region. With pairs: mirrored trunks, centre strip kept free
    symmetric = bool(ckt.get("pairs"))
    trunks, placed = {}, []  # net -> [x, ...]; placed: (x0, x1, r0, r1)

    def straddle(r, n):
        return min(term[r][n]) < 0 < max(term[r][n])

    xw = max([w2(n) for r in order[1:5] for n in term[r] if n in sym and straddle(r, n)] + [M2W])
    keep = xw / 2 + 0.22 + max(0.30, xw) + 0.05  # half width of a crossover, see below
    if symmetric:
        placed.append((-keep, keep, 0, 5))

    def free(x, n, r0, r1):
        a, b = x - w3(n) / 2, x + w3(n) / 2
        return all(
            b + M3S <= p0 or p1 + M3S <= a or r1 < q0 or q1 < r0 for p0, p1, q0, q1 in placed
        )

    def seek(n):
        xs = sorted(x for r in order[1:5] for x in term[r].get(n, []))
        return xs[len(xs) // 2]

    multi = [n for n, rs in single.items() if len(rs) > 1]
    for n in sorted(multi, key=lambda n: (-w3(n), n)):
        if n in trunks:
            continue
        r0, r1 = min(single[n]), max(single[n])
        x0, x = seek(n), None
        for k in range(8000):
            c = r3(x0 + (1 if k % 2 else -1) * (k // 2) * 0.05)
            if k < 4000 and not (xl + w3(n) / 2 <= c <= xr - w3(n) / 2):
                continue
            if free(c, n, r0, r1) and (
                not symmetric or (free(-c, n, r0, r1) and abs(c) > (w3(n) + M3S) / 2)
            ):
                x = c
                break
        assert x is not None, f"no trunk position for {n}"
        if not symmetric:
            trunks[n] = [x]
        elif n in sym:
            trunks[n], trunks[sym[n]] = [x], [-x]
        else:
            trunks[n] = [x, -x]
        for c in {x, -x} if symmetric else {x}:
            placed.append((c - w3(n) / 2, c + w3(n) / 2, r0, r1))

    # ---- m2 tracks: interval packing inside each region.
    # A pair whose halves overlap takes two tracks and swaps them at the axis, so that the picture is its own mirror
    # image except for one crossover (net a on m2, net b on m3).
    seg = {r: [] for r in order}  # (net, xa, xb, track)
    cross = []  # (region, a, b, track1, track2)
    height = {}
    for r in order[1:5]:
        tracks = []  # [width, [(a, b)], offset]

        def reach(n):
            hw = w3(n) / 2 + 0.03
            xs = term[r][n]
            t3 = trunks.get(n, [])
            return min([min(xs) - M1W / 2 - 0.03] + [t - hw for t in t3]), max(
                [max(xs) + M1W / 2 + 0.03] + [t + hw for t in t3]
            )

        def fits(tr, w, ivs):
            return tr[0] >= w and all(
                b + M2S <= p or q + M2S <= a for a, b in ivs for p, q in tr[1]
            )

        def put(w, ivs):
            for tr in tracks:
                if fits(tr, w, ivs):
                    break
            else:
                tr = [w, [], 0.0]
                tracks.append(tr)
            tr[1].extend(ivs)
            return tr

        done = set()
        for n in sorted(term[r], key=lambda n: (-w2(n), min(term[r][n]))):
            if n in done:
                continue
            a, b = reach(n)
            m = sym.get(n)
            if not symmetric:
                seg[r].append((n, a, b, put(w2(n), [(a, b)])))
            elif m is None:
                e = max(-a, b)
                seg[r].append((n, -e, e, put(w2(n), [(-e, e)])))
            else:
                done.add(m)
                if a >= M2S / 2 or b <= -M2S / 2:
                    tr = put(w2(n), [(a, b), (-b, -a)])
                    seg[r] += [(n, a, b, tr), (m, -b, -a, tr)]
                else:
                    if (
                        sum(c[1] in (n, m) for c in cross) % 2
                    ):  # take turns on metal 3, so that the pair stays balanced
                        n, m, a, b = m, n, -b, -a
                    h = w2(n) / 2
                    a, b = min(a, -keep), max(b, keep)
                    t1, t2 = [w2(n), [(a, -a)], 0.0], [w2(n), [(-b, b)], 0.0]
                    tracks += [t1, t2]
                    g = h + M2S
                    seg[r] += [(n, a, h, t1), (n, -h, b, t2), (m, -b, -g, t2), (m, g, -a, t1)]
                    cross.append((r, n, m, t1, t2))
        y = 0.0
        later = [c[3] for c in cross if c[0] == r][1:]
        for tr in tracks:
            if any(tr is t for t in later):
                y += 0.25  # metal 3 of two crossovers must not come too close
            tr[2] = y
            y += tr[0] + M2S
        height[r] = y

    # ---- vertical positions
    wmax = {t: max([u.dev["w"] for u in us] or [0.6]) for t, us in rows.items()}
    rail_h = even(max(0.48, ckt.get("rail_w", 0.48)))
    y = {}
    base_g = {"n": 0.75, "p": 0.75}  # diffusion edge to first gate track
    tail_n = max(wmax["n"] + 0.38, height["sd_n"] + 0.05)
    y["rn1"] = 0.0
    y["rn0"] = -rail_h
    y["dn"] = r3(tail_n + 0.10)  # gate-side edge of NMOS diffusion
    y["gn"] = r3(y["dn"] + base_g["n"])
    y["gp"] = r3(
        y["gn"] + height["g_n"] + 0.30 + height["g_p"]
    )  # P gate tracks grow downward from here
    y["dp"] = r3(max(y["gp"] + base_g["p"], y["dn"] + 0.9))
    tail_p = max(wmax["p"] + 0.38, height["sd_p"] + 0.05)
    y["rp0"] = r3(y["dp"] + tail_p + 0.10)
    y["rp1"] = r3(y["rp0"] + rail_h)

    def yspan(r, n, tr):
        """(y0, y1) of net n on a track."""
        o, w = tr[2], w2(n)
        if r == "sd_n":
            return y["dn"] - o - w, y["dn"] - o
        if r == "sd_p":
            return y["dp"] + o, y["dp"] + o + w
        if r == "g_n":
            return y["gn"] + o, y["gn"] + o + w
        return y["gp"] - o - w, y["gp"] - o

    def track_y(r, n, x, half=M1W / 2):
        """(y0, y1) of the m2 segment of net n that covers x."""
        for nn, a, b, tr in seg[r]:
            if nn == n and a - 1e-6 <= x - half and x + half <= b + 1e-6:
                return yspan(r, n, tr)
        raise AssertionError(f"{n} has no m2 at x = {x} in {r}")

    def via1(x, ya, yb):
        ya, yb = r3(ya), r3(yb)
        paint("via1", x - M1W / 2, ya + 0.03, x + M1W / 2, yb - 0.03)

    # ---- draw m2 tracks, crossovers and m3 trunks
    for r in order[1:5]:
        for n, a, b, tr in seg[r]:
            ya, yb = yspan(r, n, tr)
            paint("m2", a, ya, b, yb)
    for r, n, m, t1, t2 in cross:
        (p0, p1), (q0, q1) = yspan(r, n, t1), yspan(r, n, t2)
        h = w2(n) / 2
        paint("m2", -h, min(p0, q0), h, max(p1, q1))
        x0, x1 = h + 0.22, h + 0.22 + max(0.30, w2(n))
        paint("via2", -x1, q0 + 0.02, -x0, q1 - 0.02)
        paint("via2", x0, p0 + 0.02, x1, p1 - 0.02)
        paint("m3", -x1 - 0.03, q0 - 0.03, x1 + 0.03, q1 + 0.03)
        paint("m3", x0 - 0.03, min(p0, q0) - 0.03, x1 + 0.03, max(p1, q1) + 0.03)
    ry = {"rail_n": (y["rn0"], y["rn1"]), "rail_p": (y["rp0"], y["rp1"])}
    for n, xs in trunks.items():
        for x in xs:
            hw = w3(n) / 2
            spans = [track_y(r, n, x, hw) for r in order[1:5] if n in term[r]]
            spans += [ry[r] for r in ("rail_n", "rail_p") if n in term[r]]
            lo, hi = min(a for a, _ in spans), max(b for _, b in spans)
            hi = max(hi, lo + 0.8)
            paint("m3", x - hw, lo - 0.03, x + hw, hi + 0.03)
            for ya, yb in spans:
                if fault == "open" and n == ckt["fault_net"] and (ya, yb) == spans[-1]:
                    continue
                paint("via2", x - hw + 0.03, ya + 0.02, x + hw - 0.03, yb - 0.02)

    # ---- devices
    for t, us in rows.items():
        s = -1 if t == "n" else 1  # outward direction (gate side to rail)
        yd = y["d" + t]
        diff, dc = ("ndiff", "ndc") if t == "n" else ("pdiff", "pdc")

        def vbox(layer, xa, o0, xb, o1):
            """Box given by offsets from the gate-side diffusion edge, outward positive."""
            ya, yb = sorted((yd + s * o0, yd + s * o1))
            paint(layer, xa, ya, xb, yb)

        for u in us:
            w, l = u.dev["w"], u.dev["l"]
            vbox(diff, u.x, 0, u.x + u.width, w)
            for gx in u.gates():
                vbox("poly", gx, -0.30, gx + l, w + 0.13)
            for n, x in u.sd():
                vbox("li", x - C / 2, 0, x + C / 2, w)
                vbox(dc, x - C / 2, 0.08, x + C / 2, w - 0.08)
                v0, v1 = 0.08, w - 0.08  # contacts li to m1, as offsets from the gate side
                if n == RAILS[t]:
                    ya, yb = sorted((yd, y["rn1"] - 0.1 if t == "n" else y["rp0"] + 0.1))
                    paint("m1", x - M1W / 2, ya, x + M1W / 2, yb)
                else:
                    ta, tb = track_y(f"sd_{t}", n, x)
                    if (
                        ckt.get("thin_straps") and w > 1.3
                    ):  # signal net: m1 only near its track, li carries the rest
                        c = min(max(s * ((ta + tb) / 2 - yd), 0.6), w - 0.6)
                        v0, v1 = max(0.08, r3(c - 0.4)), min(w - 0.08, r3(c + 0.4))
                    e0, e1 = sorted((yd + s * (v0 - 0.08), yd + s * (v1 + 0.08)))
                    ya, yb = min(ta, e0), max(tb, e1)
                    paint("m1", x - M1W / 2, ya, x + M1W / 2, yb)
                    via1(x, ta, tb)
                vbox("viali", x - C / 2, v0, x + C / 2, v1)
            # gate strap: poly + li + m1 over all fingers, then one m1 stub to the gate track
            g = u.gates()
            xa, xb = min(g[0], u.xc - 0.165), max(g[-1] + l, u.xc + 0.165)
            vbox("poly", xa, -0.25, xb, -0.58)
            vbox("li", xa, -0.25, xb, -0.58)
            vbox("pc", xa + 0.08, -0.33, xb - 0.08, -0.33 - C)
            if ckt.get("thin_straps"):
                xa, xb = u.xc - 0.165, u.xc + 0.165
            vbox("viali", xa + 0.08, -0.33, xb - 0.08, -0.33 - C)
            vbox("m1", xa, -0.27, xb, -0.56)
            ta, tb = track_y(f"g_{t}", u.dev["g"], u.xc)
            ya, yb = min(ta, yd - s * 0.27), max(tb, yd - s * 0.27)
            sw = M1W
            if fault == "narrow" and u is us[0]:
                sw = 0.10
            paint("m1", u.xc - sw / 2, ya, u.xc + sw / 2, yb)
            if sw == M1W:
                via1(u.xc, ta, tb)
            else:
                paint("via1", u.xc - M1W / 2, ta + 0.03, u.xc + M1W / 2, tb - 0.03)
    if fault == "short":  # bridge two m2 tracks of different nets that run side by side
        x, ya, yb = next(
            (
                max(a, c) + 0.02,
                min(yspan(r, n, t) + yspan(r, m, u)),
                max(yspan(r, n, t) + yspan(r, m, u)),
            )
            for r in order[1:5]
            for n, a, b, t in seg[r]
            for m, c, d, u in seg[r]
            if n != m and 0 < u[2] - t[2] <= t[0] + 2 * M2S and min(b, d) - max(a, c) > 0.4
        )
        paint("m2", x, ya, x + 0.3, yb)

    # ---- rails, taps, well
    if any(True for _ in rows["p"]):
        paint("nwell", xl - 0.40, y["dp"] - 0.25, xr + 0.40, y["rp1"] + 0.25)
    for t, sd, sc in (("n", "psd", "psc"), ("p", "nsd", "nsc")):
        a, b = ry["rail_" + t]
        paint(sd, xl, a, xr, b)
        paint("li", xl, a, xr, b)
        paint(sc, xl + 0.12, a + 0.12, xr - 0.12, b - 0.12)
        paint("viali", xl + 0.12, a + 0.12, xr - 0.12, b - 0.12)
        paint("m1", xl, a, xr, b)
        paint("via1", xl + 0.06, a + 0.06, xr - 0.06, b - 0.06)
        paint("m2", xl, a, xr, b)

    # ---- ports
    for i, n in enumerate(ckt["ports"], 1):
        if n in RAILS.values():
            a, b = ry["rail_n" if n == "vss" else "rail_p"]
            x0, x1, lay = xl + 0.1, xl + 0.4, "m2"
        else:
            r, x0, tr = next(
                (r, a + 0.02, tr) for r in order[1:5] for nn, a, _, tr in seg[r] if nn == n
            )
            (a, b), x1, lay = yspan(r, n, tr), x0 + 0.2, "m2"
        T.append(f"box {r3(x0)}um {r3(a + 0.05)}um {r3(x1)}um {r3(b - 0.05)}um; label {n} c {lay}")
        T.append(f"port make {i}")
    for n in sorted(
        {n for r in order[1:5] for n, *_ in seg[r]} - set(ckt["ports"])
    ):  # names for the extracted netlist
        r, x0, tr = next(
            (r, a + 0.02, tr) for r in order[1:5] for nn, a, _, tr in seg[r] if nn == n
        )
        a, b = yspan(r, n, tr)
        T.append(
            f"box {r3(x0)}um {r3(a + 0.05)}um {r3(x0 + 0.2)}um {r3(b - 0.05)}um; label {n} c m2"
        )
    info = dict(
        width_um=round(xr - xl + 0.8, 2),
        height_um=round(y["rp1"] - y["rn0"] + 0.25, 2),
        wirelength_estimate_um=round(wl, 1),
        order_n=[u.dev["name"] for u in rows["n"]],
        order_p=[u.dev["name"] for u in rows["p"]],
        trunks=len(trunks),
    )
    return T, info


def netlist(ckt, wire=None):
    """Schematic netlist: one line per finger, with the source/drain areas the generator will draw.

    wire = {net: fF} adds one capacitor per net (sizing only, never for LVS). Nets without a
    device are left out: a net held by a capacitor alone has no defined voltage, and ngspice may stop.
    """
    model = {"n": "sky130_fd_pr__nfet_01v8", "p": "sky130_fd_pr__pfet_01v8"}
    out = [f".subckt {ckt['name']} {' '.join(ckt['ports'])}"]
    k = 0
    end, half = C + 2 * GC, (C + 2 * GC) / 2
    split = {a for p in ckt.get("pairs", []) for a in p}
    for d in ckt["devs"]:
        parts = [d["nf"]] if (not ckt.get("pairs") or d["name"] in split) else [d["nf"] // 2] * 2
        for nf in parts:
            for i in range(nf):
                s, dr = (d["s"], d["d"]) if i % 2 == 0 else (d["d"], d["s"])
                el, er = end if i == 0 else half, end if i == nf - 1 else half
                w = d["w"]

                def ar(e):
                    return (w * e, 2 * (w + e) if e == end else w + 2 * e)

                (al, pl), (a2, p2) = ar(el), ar(er)
                # left terminal s, right terminal dr; write as drain=dr source=s
                out.append(
                    f"XM{k} {dr} {d['g']} {s} {RAILS[d['t']]} {model[d['t']]} w={w:g} l={d['l']:g} "
                    f"ad={a2:.4g} as={al:.4g} pd={p2:.4g} ps={pl:.4g}"
                )
                k += 1
    nets = {d[k] for d in ckt["devs"] for k in "dgs"}
    for i, (n, c) in enumerate((wire or {}).items()):
        if n in nets:
            out.append(f"Cw{i} {n} vss {c:.3f}f")
    return "\n".join(out + [".ends", ""])


def device_count(ckt):
    """Transistors that LVS has to find (one per finger)."""
    return sum(d["nf"] for d in ckt["devs"])
