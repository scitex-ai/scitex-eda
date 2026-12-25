"""Charge pump: output-voltage sweep of both currents, then the charge of short pulses into a held output."""

from __future__ import annotations

import numpy as np

from ._common import check, control, dut, tran


def bench(sim, d, tag, netfile, targets, cond, point, pulses=True):
    vdd, cur = point["vdd_v"], {}
    at = (point["corner"], point["temp_c"])
    head = [dut(netfile, "charge_pump"), f"Vdd vdd 0 {vdd}\nIref vdd iref {cond['iref_ua']}u"]
    for st, (u, dn) in dict(up=(0, 0), down=(vdd, vdd), off=(vdd, 0)).items():
        body = head + [
            f"Vu upb 0 {u}\nVd dn 0 {dn}\nVo out 0 0.9",
            f".dc Vo 0.1 {vdd - 0.1:g} 0.05\n{control(['i(vo)'])}",
        ]
        v, cur[st] = sim.run(d, f"{tag}_{st}", "\n".join(body), *at)[:2]
    # i(vo) flows into the held output, that is out of the pump
    iu, idn, ioff = cur["up"] * 1e6, -cur["down"] * 1e6, cur["off"] * 1e6
    w = (v >= targets["v_lo_v"] - 1e-6) & (v <= targets["v_hi_v"] + 1e-6)
    mm = (iu - idn) / ((iu + idn) / 2)
    mismatch = float(np.abs(mm[w]).max() * 100)
    i_err = float(max(np.abs(x[w] / targets["i_ua"] - 1).max() for x in (iu, idn)) * 100)
    r = dict(
        i_up_ua=[float(iu[w].min()), float(iu[w].max())],
        i_down_ua=[float(idn[w].min()), float(idn[w].max())],
        mismatch_pct=mismatch,
        i_error_pct=i_err,
        leak_off_ua=float(np.abs(ioff[w]).max()),
        curve=dict(v=v.round(3).tolist(), up=iu.round(3).tolist(), down=idn.round(3).tolist()),
        checks=[
            check("mismatch", mismatch, "<=", targets["mismatch_max"] * 100, "%"),
            check("current error", i_err, "<=", targets["i_tol"] * 100, "%"),
        ],
    )
    if pulses:
        r.update(_pulses(sim, d, tag, head, targets, cond, vdd, at))
    return r


def _pulses(sim, d, tag, head, targets, cond, vdd, at):
    """Reported, not judged: net charge when UP and DOWN are on together."""
    T, pw, e, q = cond["period_ns"] * 1e-9, cond["pulse_ns"] * 1e-9, 50e-12, {}
    for st, (u, dn) in dict(both=(1, 1), up=(1, 0), down=(0, 1)).items():
        up = f"pulse({vdd} 0 2n {e} {e} {pw:g} {T:g})" if u else f"{vdd}"
        down = f"pulse(0 {vdd} 2n {e} {e} {pw:g} {T:g})" if dn else "0"
        body = head + [f"Vu upb 0 {up}", f"Vd dn 0 {down}", "Vo out 0 0.9"]
        body.append(tran(3 * T, 1e-11, ["i(vo)"]))
        t, i = sim.run(d, f"{tag}_q{st}", "\n".join(body), *at)[:2]
        m = (t >= 2 * T) & (t <= 3 * T)
        q[st] = float(np.trapezoid(i[m], t[m]) * 1e15)
    ideal = targets["i_ua"] * 1e-6 * pw * 1e15
    return dict(
        pulse_charge_fc=q,
        net_charge_both_pct=q["both"] / ideal * 100,
        up_down_charge_mismatch_pct=(q["up"] + q["down"]) / ideal * 100,
    )
