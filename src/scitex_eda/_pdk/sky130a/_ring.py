"""Layout generator for rings of current-starved inverters on SKY130: columns in, Magic paint script out.

A circuit is a list of columns, each one PMOS strip over one NMOS strip. Sizes in um.
  kind "inv"   : one device per strip                 (gate = a, drain = y)
  kind "stage" : starving device + switch in series   (gates vctl/vbp + a, drain = y)
  kind "bias"  : NMOS with gate vctl, diode PMOS      (drain = vbp)
No hand drawing: every coordinate is computed from the sizes.
"""

N, P = "sky130_fd_pr__nfet_01v8", "sky130_fd_pr__pfet_01v8"
C = 0.17  # contact size
GC = 0.10  # gate edge to source/drain contact edge
GAP = 0.50  # diffusion to diffusion between columns
DIFF = 0.37  # contacted source/drain length drawn by the generator
MID = 0.28  # uncontacted diffusion shared by the two series gates


def devices(ckt):
    """Flat list (name, d, g, s, b, model, w, l, ad, as, pd, ps)."""
    out = []

    def dev(d, g, s, m, w, l, ed, es):
        b = "vss" if m == N else "vdd"

        def ap(e):  # drawn area / perimeter for each terminal
            return (w * e, 2 * (w + e)) if e == DIFF else (w * e / 2, e)

        (ad, pd), (as_, ps) = ap(ed), ap(es)
        out.append((f"XM{len(out)}", d, g, s, b, m, w, l, ad, as_, pd, ps))

    for i, c in enumerate(ckt["cols"]):
        for m, w, rail, sg in ((N, c["wn"], "vss", "vctl"), (P, c["wp"], "vdd", "vbp")):
            if c["kind"] == "inv":
                dev(c["y"], c["a"], rail, m, w, c["li"], DIFF, DIFF)
            elif c["kind"] == "bias":
                dev("vbp", sg, rail, m, w, c["ls"], DIFF, DIFF)
            else:
                x = f"x{i}{'n' if m == N else 'p'}"
                dev(x, sg, rail, m, w, c["ls"], MID, DIFF)
                dev(c["y"], c["a"], x, m, w, c["li"], DIFF, MID)
    return out


def netlist(ckt, wire=None):
    """wire: net -> extracted wire capacitance in fF, added to ground (sizing only)."""
    L = [f".subckt {ckt['name']} {' '.join(ckt['ports'])}"]
    for nm, d, g, s, b, m, w, l, ad, as_, pd, ps in devices(ckt):
        L.append(
            f"{nm} {d} {g} {s} {b} {m} w={w:g} l={l:g} ad={ad:.4g} as={as_:.4g} pd={pd:.4g} ps={ps:.4g}"
        )
    nets = {x for d in devices(ckt) for x in d[1:4]} - {"vss", "vdd", "vctl"}
    for k, v in (wire or {}).items():
        if k in nets:
            L.append(f"Cw_{k} {k} vss {v:g}f")
    return "\n".join(L + [".ends", ""])


def device_count(ckt):
    """Transistors that LVS has to find."""
    return len(devices(ckt))


def generate(ckt, fault=None):
    """Return (Magic commands, info). fault = 'narrow' | 'open' | 'short' plants a deliberate error."""
    T, r3 = [], lambda v: round(round(v / 0.005) * 0.005, 3)

    def paint(layer, x0, y0, x1, y1):
        T.append(f"box {r3(x0)}um {r3(y0)}um {r3(x1)}um {r3(y1)}um; paint {layer}")

    def label(txt, layer, x0, y0, x1, y1, port):
        T.append(f"box {r3(x0)}um {r3(y0)}um {r3(x1)}um {r3(y1)}um; label {txt} c {layer}")
        T.append(f"port make {port}")

    cols = ckt["cols"]
    wnm, wpm = max(c["wn"] for c in cols), max(c["wp"] for c in cols)
    yn0 = 0.0  # NMOS diffusion bottom
    yp1 = wnm + 1.50 + wpm  # PMOS diffusion top
    yc = wnm + 0.72  # signal channel centre
    ynt, ypt = yn0 - 0.60, yp1 + 0.62  # gate-bias tracks (vctl, vbp)
    yvs, yvd = yn0 - 1.35, yp1 + 1.40  # rails
    starved = any(c["kind"] != "inv" for c in cols)

    def strip(x, w, l_list, is_p):
        """Diffusion strip with contacts at both ends; returns gate left edges and drain contact x."""
        d, dc = ("pdiff", "pdc") if is_p else ("ndiff", "ndc")
        y0, y1 = (yp1 - w, yp1) if is_p else (yn0, yn0 + w)
        g, xx = [], x + GC + C + GC
        for i, l in enumerate(l_list):
            g.append(xx)
            xx += l + (MID if i < len(l_list) - 1 else 0)
        xd = xx + GC
        paint(d, x, y0, xd + C + GC, y1)
        for i, l in enumerate(l_list):
            paint("poly", g[i], y0 - 0.13, g[i] + l, y1 + 0.13)
        for cx in (x + GC, xd):
            paint("li", cx, y0, cx + C, y1)
            paint(dc, cx, y0 + 0.08, cx + C, y1 - 0.08)
        # source to rail
        if is_p:
            paint("li", x + GC, y1 - 0.1, x + GC + C, yvd)
        else:
            paint("li", x + GC, yvs, x + GC + C, y0 + 0.1)
        return g, xd, y0, y1

    def tap_gate(gl, l, yt, ydiff, xr):
        """Bias gate down/up to its metal1 track, contact offset to the right."""
        paint("poly", gl, min(yt - C, ydiff), gl + l, max(yt + C, ydiff))
        paint("poly", gl, yt - 0.165, gl + 0.35, yt + 0.165)
        paint("li", gl + 0.10, yt - 0.165, xr, yt + 0.165)
        paint("pc", gl + 0.10, yt - C / 2, gl + 0.10 + C, yt + C / 2)
        paint("viali", gl + 0.45, yt - C / 2, gl + 0.45 + C, yt + C / 2)

    x, prev_d, info = 0.0, None, []
    for i, c in enumerate(cols):
        k = c["kind"]
        ll = [c["li"]] if k == "inv" else [c["ls"]] if k == "bias" else [c["ls"], c["li"]]
        gn, xd, n0, n1 = strip(x, c["wn"], ll, False)
        gp, _, p0, p1 = strip(x, c["wp"], ll, True)
        last = i == len(cols) - 1
        if fault == "narrow" and last:
            paint("m1", xd, yc - 0.6, xd + 0.10, yc - 0.3)  # 0.10 um wide metal1
        if fault == "short" and last:
            paint("li", prev_d, yc - C / 2, xd + C, yc + C / 2)  # output tied to the net before it
        if fault == "open" and last:
            paint("li", xd, n1 - 0.1, xd + C, yc - 0.3)  # drain wire interrupted
            paint("li", xd, yc - C / 2, xd + C, p0 + 0.1)
        else:
            paint("li", xd, n1 - 0.1, xd + C, p0 + 0.1)  # N drain to P drain
        if k != "inv":
            tap_gate(gn[0], c["ls"], ynt, n0, gn[0] + 0.70)
            tap_gate(gp[0], c["ls"], ypt, p1, max(gp[0] + 0.70, xd + C if k == "bias" else 0))
        if k == "bias":
            paint("li", xd, p1 - 0.1, xd + C, ypt + 0.165)  # diode: P drain up to vbp
        if k != "bias":
            gl, l = gn[-1], c["li"]
            paint("poly", gl, n1, gl + l, p0)  # common gate
            paint("poly", gl - 0.33, yc - 0.165, gl + l, yc + 0.165)
            ca = gl - 0.25
            paint("li", ca, yc - 0.165, ca + C, yc + 0.165)
            paint("pc", ca, yc - C / 2, ca + C, yc + C / 2)
            fb = ckt.get("feedback")
            if prev_d is not None and not (fb and i == 1):
                paint("li", prev_d, yc - C / 2, ca + C, yc + C / 2)
            else:  # input arrives on metal1
                paint("li", ca - 0.43, yc - C / 2, ca + C, yc + C / 2)
                paint("viali", ca - 0.35, yc - C / 2, ca - 0.35 + C, yc + C / 2)
                paint("m1", ca - 0.43, yc - 0.20, ca - 0.10, yc + 0.20)
                xin = ca - 0.35
        if (
            c["y"] not in ckt["ports"]
        ):  # net name only, no geometry: lets the extracted C feed the sizing
            T.append(
                f"box {r3(xd)}um {r3(n1)}um {r3(xd + C)}um {r3(n1 + C)}um; label {c['y']} c li"
            )
        info.append((x, xd))
        prev_d = xd
        x = xd + C + GC + GAP

    xe = x - GAP
    fb = ckt.get("feedback")
    if fb:  # ring feedback on metal1 through the channel
        xf = info[fb][1] + C + 0.12
        paint("viali", xf, yc - C / 2, xf + C, yc + C / 2)
        paint("m1", xin - 0.08, yc - 0.13, xf + C + 0.08, yc + 0.13)
    # output pin
    xo = info[-1][1]
    paint("li", xo, yc - C / 2, xo + C + 0.60, yc + C / 2)
    paint("viali", xo + C + 0.30, yc - C / 2, xo + 2 * C + 0.30, yc + C / 2)
    paint("m1", xo + C + 0.20, yc - 0.20, xo + C + 0.65, yc + 0.20)
    label(ckt["probe"], "m1", xo + C + 0.25, yc - 0.1, xo + C + 0.45, yc + 0.1, 2)
    if not fb:
        label("a", "m1", xin - 0.02, yc - 0.1, xin + 0.15, yc + 0.1, 1)
    # rails with continuous taps
    xl, xr = -0.10, xe + 0.10
    if starved:
        paint("m1", xl, ynt - 0.15, xr, ynt + 0.15)
        paint("m1", xl, ypt - 0.15, xr, ypt + 0.15)
        label("vctl", "m1", xl + 0.05, ynt - 0.1, xl + 0.35, ynt + 0.1, 1)
    paint("nwell", xl - 0.25, yp1 - wpm - 0.30, xr + 0.25, yvd + 0.45)
    for y, sd, sc, nm, port in ((yvs, "psd", "psc", "vss", 4), (yvd, "nsd", "nsc", "vdd", 3)):
        paint(sd, xl, y - 0.205, xr, y + 0.205)
        paint("li", xl, y - 0.205, xr, y + 0.205)
        paint(sc, xl + 0.12, y - C / 2, xr - 0.12, y + C / 2)
        paint("viali", xl + 0.12, y - C / 2, xr - 0.12, y + C / 2)
        paint("m1", xl, y - 0.24, xr, y + 0.24)
        label(nm, "m1", xl + 0.05, y - 0.1, xl + 0.35, y + 0.1, port)
    return T, dict(width_um=r3(xr - xl + 0.5), height_um=r3(yvd - yvs + 0.9))
