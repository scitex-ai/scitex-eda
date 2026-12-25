"""Transmit driver: PRBS-7 eye at the load, checked bit by bit."""

from __future__ import annotations

from ._common import band, bits_to_pts, check, dut, eye, prbs7, pwl, tran


def bench(sim, d, tag, netfile, targets, cond, point, nbits=131):
    ui, vdd = 1e-9 / targets["rate_gbps"], point["vdd_v"]
    b, rise = prbs7(nbits), cond["in_rise_ps"] * 1e-12
    body = [
        dut(netfile, "tx_driver"),
        f"Vdd vdd 0 {vdd}\nVterm vt 0 {vdd}\nIref vdd iref {cond['iref_ua']}u",
        pwl("Vp", "inp", bits_to_pts([vdd * x for x in b], ui, rise)),
        pwl("Vn", "inn", bits_to_pts([vdd * (1 - x) for x in b], ui, rise)),
    ]
    for x in ("outp", "outn"):
        body.append(f"R{x} vt {x} {cond['load_ohm_to_vdd']}\nC{x} {x} 0 {cond['load_pf']}p")
    probes = ["v(outp)", "v(outn)", "i(vdd)", "i(vterm)"]
    body.append(tran(nbits * ui, ui / 200, probes))
    t, p, n, i1, i2 = sim.run(d, tag, "\n".join(body), point["corner"], point["temp_c"])
    r = eye(t, p - n, b, ui)
    r["power_mw"] = float(-(i1 + i2)[t > 4 * ui].mean() * 1e3) * vdd
    r["checks"] = [
        check("bit errors", r.get("bit_errors"), "<=", 0),
        check(
            "swing",
            r.get("swing_mv"),
            "within",
            band(targets["swing_mv"], targets["swing_tol"]),
            "mV",
        ),
        check("eye height", r.get("eye_height_mv"), ">=", targets["eye_height_min_mv"], "mV"),
        check("eye width", r.get("eye_width_ui"), ">=", targets["eye_width_min_ui"], "UI"),
    ]
    return r
