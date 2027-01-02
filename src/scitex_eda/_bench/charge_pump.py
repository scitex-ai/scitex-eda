"""Charge pump: output-voltage sweep of both currents, then the charge of short pulses into a held output."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import numpy as np

from .._tools._ngspice import SimulationError
from ._common import check, control, dut, not_computed, tran

RAMPS = (1e-7, 1e-6, 1e-5)  # supply ramps of the start-up test, s
NOT_CHECKED = dict(
    startup_us="start-up (no target startup_us)",
    pulse_charge_max="balance of short pulses (no target pulse_charge_max)",
    mismatch_yield_min="random device mismatch (no target mismatch_yield_min)",
)
STARTED = 0.2  # a current has arrived when it stays within 20 % of its target


def full_sweep(v, targets):
    """Refuse a sweep that does not cover the output range: a part of it must not be judged as the whole."""
    v = np.atleast_1d(v)
    if v[0] > targets["v_lo_v"] + 1e-6 or v[-1] < targets["v_hi_v"] - 1e-6:
        raise SimulationError(f"the output sweep stopped: it covers {v[0]:g} to {v[-1]:g} V only")


def full_time(t, tstop, name):
    """Refuse a run that ended early. Its missing part must not count as zero charge or a steady current."""
    if t[-1] < tstop * (1 - 1e-4):
        raise SimulationError(f"{name}: the simulation stopped at {t[-1]:g} s of {tstop:g} s")


def sweep_ends(targets, vdd, step=0.05):
    """Ends of the shown curve: 0.1 V inside the supply rails, moved outwards in whole steps to cover the range."""
    lo, hi = min(0.1, targets["v_lo_v"]), max(vdd - 0.1, targets["v_hi_v"])
    first = 0.1 - step * np.ceil((0.1 - lo) / step - 1e-9)
    last = 0.1 + step * np.ceil((hi - 0.1) / step - 1e-9)
    return round(float(first), 6), round(float(last), 6)


def sweep_step(lo, hi, largest=0.05):
    """Largest step up to `largest` that ends exactly at hi."""
    return (hi - lo) / max(1, int(np.ceil((hi - lo) / largest - 1e-9)))


def in_range(v, targets, *currents):
    """The currents at every swept voltage inside the output range and, interpolated, at both of its ends."""
    lo, hi = targets["v_lo_v"], targets["v_hi_v"]
    at = np.concatenate([[lo], v[(v > lo + 1e-6) & (v < hi - 1e-6)], [hi]])
    return [np.interp(at, v, i) for i in currents]


def bench(sim, d, tag, netfile, targets, cond, point, pulses=True):
    vdd, cur = point["vdd_v"], {}
    at = (point["corner"], point["temp_c"])
    head = [dut(netfile, "charge_pump"), f"Vdd vdd 0 {vdd}\nIref vdd iref {cond['iref_ua']}u"]
    first, last = sweep_ends(targets, vdd)
    for st, (u, dn) in dict(up=(0, 0), down=(vdd, vdd), off=(vdd, 0)).items():
        body = head + [
            f"Vu upb 0 {u}\nVd dn 0 {dn}\nVo out 0 0.9",
            f".dc Vo {first:g} {last:g} 0.05\n{control(['i(vo)'])}",
        ]
        v, cur[st] = sim.run(d, f"{tag}_{st}", "\n".join(body), *at)[:2]
        full_sweep(v, targets)
    # i(vo) flows into the held output, that is out of the pump
    iu, idn, ioff = cur["up"] * 1e6, -cur["down"] * 1e6, cur["off"] * 1e6
    u, n, off = in_range(v, targets, iu, idn, ioff)
    mismatch = float(np.abs((u - n) / ((u + n) / 2)).max() * 100)
    i_err = float(max(np.abs(x / targets["i_ua"] - 1).max() for x in (u, n)) * 100)
    r = dict(
        i_up_ua=[float(u.min()), float(u.max())],
        i_down_ua=[float(n.min()), float(n.max())],
        mismatch_pct=mismatch,
        i_error_pct=i_err,
        leak_off_ua=float(np.abs(off).max()),
        curve=dict(v=v.round(3).tolist(), up=iu.round(3).tolist(), down=idn.round(3).tolist()),
        checks=[
            check("mismatch", mismatch, "<=", targets["mismatch_max"] * 100, "%"),
            check("current error", i_err, "<=", targets["i_tol"] * 100, "%"),
        ],
    )
    r["not_checked"] = [text for k, text in NOT_CHECKED.items() if k not in targets]
    if pulses or "pulse_charge_max" in targets:
        r.update(_pulses(sim, d, tag, head, targets, cond, vdd, at))
    if "pulse_charge_max" in targets:
        at_v = {0.9: r["net_charge_both_pct"]}
        for vo in (targets["v_lo_v"], targets["v_hi_v"]):
            x = _pulses(sim, d, f"{tag}_v{vo:g}", head, targets, cond, vdd, at, vo)
            at_v[vo] = x["net_charge_both_pct"]
        r["net_charge_at_v"] = {f"{k:g}": v for k, v in sorted(at_v.items())}
        left = float(np.abs(list(at_v.values())).max())  # NaN stays NaN and is a miss
        r["checks"].append(
            check("pulse charge", left, "<=", targets["pulse_charge_max"] * 100, "%")
        )
    if "startup_us" in targets:
        s = _startup(sim, d, tag, netfile, targets, cond, vdd, at)
        r["startup"] = s
        times = [x["time_us"] for x in s]
        worst = None if None in times else max(times)
        r["checks"].append(check("start-up", worst, "<=", targets["startup_us"], "us"))
    return r


def measure_random(sim, d, netfile, targets, cond, point, runs=40, jobs=2):
    """Share of seeded mismatch draws whose UP/DOWN difference stays within mismatch_max over the output range.

    The mismatch models exist for the typical process only, so the requirements must name corner tt.
    A draw that cannot be simulated never counts as within. When such draws could decide the verdict,
    the share is not computed; it is not a miss. 40 draws give a share to about 8 % (1 s.e.).
    """
    vdd = point["vdd_v"]
    head = [dut(netfile, "charge_pump"), f"Vdd vdd 0 {vdd}\nIref vdd iref {cond['iref_ua']}u"]
    lo, hi = targets["v_lo_v"], targets["v_hi_v"]
    sweep = f".dc Vo {lo} {hi} {sweep_step(lo, hi)!r}"

    lost = []

    def one(seed):
        cur = {}
        try:
            for st, level in (("up", 0), ("down", vdd)):
                body = head + [
                    f"Vu upb 0 {level}\nVd dn 0 {level}\nVo out 0 0.9",
                    f"{sweep}\n{control(['i(vo)'])}",
                ]
                v, i = sim.run(
                    d, f"mc{seed}{st}", "\n".join(body), "mm_fast", point["temp_c"], seed=seed
                )[:2]
                full_sweep(v, targets)
                cur[st] = i if st == "up" else -i
        except RuntimeError as e:
            lost.append(f"draw {seed}: {e}"[:200])
            return None
        u, n = cur["up"], cur["down"]
        if (u <= 0).any() or (n <= 0).any():  # a current that is off or flows the wrong way
            return None
        return float(np.abs((u - n) / ((u + n) / 2)).max() * 100)

    with ThreadPoolExecutor(jobs) as ex:
        v = list(ex.map(one, range(1, runs + 1)))
    x = [a for a in v if a is not None]
    within = sum(a <= targets["mismatch_max"] * 100 for a in x)
    share, least = within / runs * 100, targets["mismatch_yield_min"] * 100
    c = check("mismatch yield", share, ">=", least, "%")
    if lost and not c["met"] and (within + len(lost)) / runs * 100 >= least:
        c = not_computed(c, f"{len(lost)} of {runs} draws could not be simulated, first: {lost[0]}")
    return dict(
        corner="tt",
        runs=runs,
        failed=runs - len(x),
        not_simulated=len(lost),
        within=within,
        median_pct=float(np.median(x)) if x else None,
        max_pct=max(x) if x else None,
        values=x,
        checks=[c],
    )


def settle_steps(t, i):
    """Mean of neighbouring time steps. The simulator can alternate around the true current from step to step."""
    return t[1:], (i[1:] + i[:-1]) / 2


def arrival(t, i, goal, t0):
    """Time after t0 from which the current stays near its goal. None when it is not there at the end."""
    out = ~(np.abs(i / goal - 1) <= STARTED)  # NaN has not arrived
    if out[-1]:
        return None
    last = np.flatnonzero(out)
    return max(0.0, float(t[last[-1] + 1] - t0)) if len(last) else 0.0


def startup_deck(vdd, iref_ua, up, ramp, late, tstop):
    """Everything rises from zero. The reference comes with the supply or after it.

    The reference source cannot push its node above the supply. An ideal current source can, by many volts,
    and then shows a circuit in a state that no chip reaches.
    """
    r0 = 1.5 * ramp if late else 0.0
    rise = f"pwl(0 0 {ramp:g} {vdd})"
    return "\n".join(
        [
            f"Vdd vdd 0 {rise}",
            f"Vk k 0 pwl(0 0 {r0 + 1e-12:g} 0 {r0 + ramp:g} 1)",
            f"Bref vdd iref I={iref_ua * 1e-6:g}*v(k)*tanh(max(v(vdd)-v(iref),0)/0.1)",
            f"Vu upb 0 {'0' if up else rise}",
            f"Vd dn 0 {'0' if up else rise}",
            f"Vo out 0 pwl(0 0 {ramp:g} {vdd / 2:g})",
            tran(tstop, tstop / 2000, ["i(vo)"]),
        ]
    )


def _startup(sim, d, tag, netfile, targets, cond, vdd, at):
    """Both currents, each in its own run: switching one on can wake a circuit that did not start by itself."""
    rows, wait = [], targets["startup_us"] * 1e-6
    for k, ramp in enumerate(RAMPS):
        for late in (False, True):
            t0 = ramp * (2.5 if late else 1)
            for up in (True, False):
                tstop = t0 + 1.5 * wait
                deck = startup_deck(vdd, cond["iref_ua"], up, ramp, late, tstop)
                name = f"{tag}_s{k}{'l' if late else 'w'}{'u' if up else 'd'}"
                body = f"{dut(netfile, 'charge_pump')}\n{deck}"
                t, i = sim.run(d, name, body, *at)[:2]
                full_time(t, tstop, name)
                t, i = settle_steps(t, i)
                goal = targets["i_ua"] * 1e-6 * (1 if up else -1)
                x = arrival(t, i, goal, t0)
                rows.append(
                    dict(
                        current="up" if up else "down",
                        ramp_us=round(ramp * 1e6, 6),
                        reference="after the supply" if late else "with the supply",
                        time_us=None if x is None else x * 1e6,
                        end_ua=float(abs(i[-1]) * 1e6),
                    )
                )
    return rows


def _pulses(sim, d, tag, head, targets, cond, vdd, at, vo=0.9):
    """Net charge when UP and DOWN are on together. Judged when the requirements name pulse_charge_max."""
    T, pw, e, q = cond["period_ns"] * 1e-9, cond["pulse_ns"] * 1e-9, 50e-12, {}
    for st, (u, dn) in dict(both=(1, 1), up=(1, 0), down=(0, 1)).items():
        up = f"pulse({vdd} 0 2n {e} {e} {pw:g} {T:g})" if u else f"{vdd}"
        down = f"pulse(0 {vdd} 2n {e} {e} {pw:g} {T:g})" if dn else "0"
        body = head + [f"Vu upb 0 {up}", f"Vd dn 0 {down}", f"Vo out 0 {vo}"]
        body.append(tran(3 * T, 1e-11, ["i(vo)"]))
        t, i = sim.run(d, f"{tag}_q{st}", "\n".join(body), *at)[:2]
        full_time(t, 3 * T, f"{tag}_q{st}")
        m = (t >= 2 * T) & (t <= 3 * T)
        q[st] = float(np.trapezoid(i[m], t[m]) * 1e15)
    ideal = targets["i_ua"] * 1e-6 * pw * 1e15
    return dict(
        pulse_charge_fc=q,
        net_charge_both_pct=q["both"] / ideal * 100,
        up_down_charge_mismatch_pct=(q["up"] + q["down"]) / ideal * 100,
    )
