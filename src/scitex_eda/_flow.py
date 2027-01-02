"""Frozen requirements -> size -> layout -> checks -> extraction -> independent bench -> next round or verdict."""

from __future__ import annotations

import json
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import _pex, _physical
from ._bench._common import not_computed
from ._circuits import Context, get_circuit
from ._pdk import get_pdk
from ._requirements import PEX_LIMIT, POINT, SEARCH, load_frozen
from ._result import SCHEMA, Result, describe, judge
from ._toolchain import check_toolchain
from ._tools._config import ToolchainError, load_toolchain
from ._tools._ngspice import SimulationError, Simulator

VCTL = [0.6, 0.7, 0.8, 0.9, 1.0, 1.2, 1.5, 1.8]


def _logger(path: Path):
    t0 = time.time()

    def log(*parts):
        line = f"[{time.time() - t0:6.0f}s] " + " ".join(map(str, parts))
        sys.stderr.write(line + "\n")
        sys.stderr.flush()
        with path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")

    return log


def _open(frozen, run_dir, jobs):
    """Check everything that can be checked before the first simulation."""
    req, run_dir = load_frozen(frozen), Path(run_dir).resolve()  # the programs run elsewhere
    if run_dir.exists() and any(run_dir.iterdir()):
        raise FileExistsError(f"{run_dir} is not empty: every run gets its own folder")
    report = check_toolchain(req.pdk)
    if not report.ok:
        raise ToolchainError("; ".join(report.problems))
    run_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(req.path, run_dir / "requirements.lock.json")
    cir, pdk = get_circuit(req.circuit), get_pdk(req.pdk)
    cond = req.conditions
    ctx = Context(
        circuit=cir,
        pdk=pdk,
        sim=Simulator(load_toolchain(), pdk),
        targets=req.targets,
        conditions={k: v for k, v in cond.items() if k not in POINT},
        start=dict(cir.start, **req.data.get("start", {})),
        point={k: cond[k] for k in POINT},
        corners=req.corners,
        search=dict(SEARCH, **req.data.get("search", {})),
        jobs=jobs,
        log=_logger(run_dir / "run.log"),
    )
    return req, run_dir, ctx, report


def _met(values) -> bool:
    return bool(values) and all(c["met"] for c in values["checks"])


def _bench(ctx, d, tag, net, point):
    """Run the independent bench. When it does not finish, its targets are "not computed": no crash, no miss."""
    try:
        return ctx.circuit.bench(ctx.sim, d, tag, net, ctx.targets, ctx.conditions, point)
    except Exception as e:  # noqa: BLE001  the reason is kept in the result
        ctx.log("  bench", tag, "failed:", repr(e)[:200])
        blank = dict(name="bench", value=None, op=">=", limit=0, unit="", met=False)
        blank = not_computed(blank, repr(e)[:300])
        left_out = ["every target (the bench did not finish)"]
        return dict(error=repr(e)[:300], checks=[blank], not_checked=left_out)


def _run_corners(ctx, d, net) -> dict:
    """Same bench at the further conditions, and the tuning curve where there is one."""
    out = {}
    with ThreadPoolExecutor(ctx.jobs) as ex:
        jobs = {c["name"]: ex.submit(_bench, ctx, d, c["name"], net, c) for c in ctx.corners}
        res = {k: f.result() for k, f in jobs.items()}
    for c in ctx.corners:
        x = dict(c, **res[c["name"]])
        x["values_met"] = x["met"] = _met(x)
        lost = _lost(x)
        if ctx.circuit.sweep:
            x.update(_sweep(ctx, d, f"{c['name']}_curve", net, c))
            if c["judge"] == "tuning_range":
                x["met"] = x["covers_target"]
                lost = None if x["met"] else _lost_curve(x)
        if lost:
            x["not_computed"] = lost
        out[c["name"]] = x
        word = "met" if x["met"] else "not computed" if lost else "missed"
        ctx.log("  corner", c["name"], _short(x), word, f"({c['judge']})")
    return out


def _lost(values):
    """Why a value was not computed. None when every simulation finished."""
    return next((c["not_computed"] for c in values["checks"] if c.get("not_computed")), None)


def _lost_curve(x):
    """A tuning curve with holes cannot prove that the target is out of reach."""
    lost = x.get("curve_not_computed")
    return lost and "; ".join(f"control voltage {v} V: {why}" for v, why in lost.items())


def _sweep(ctx, d, tag, net, point):
    vctl = ctx.search["vctl_sweep_v"] or VCTL
    return ctx.circuit.sweep(
        ctx.sim, d, tag, net, ctx.targets, ctx.conditions, point, vctl, ctx.jobs
    )


def _short(values) -> str:
    return ", ".join(
        f"{c['name']} {'not computed' if c.get('not_computed') else c['value']} {c['unit']}".strip()
        for c in values["checks"]
    )


def _run_round(ctx, d, guard, limit):
    """One round. Returns (record, guard, final?)."""
    d.mkdir(parents=True)
    try:
        params, guard, table = ctx.circuit.size(ctx, d / "sizing", guard)
    except SimulationError as e:
        ctx.log("  sizing failed:", e)
        h = dict(params=None, tried=0, guard=dict(guard), sizes_not_computed=1)
        return dict(h, stopped=f"the sizing was not computed: {e}"), guard, True
    (d / "sizing.json").write_text(json.dumps(table, indent=1))
    if (
        params is not None
    ):  # without a size, the simulator logs named in the table are the only trace
        shutil.rmtree(
            d / "sizing", ignore_errors=True
        )  # hundreds of small files; the table is kept
    h = dict(params=params, tried=len(table), guard=dict(guard))
    if params is None:
        lost = sum("why" in row for row in table)
        why = "no size meets the targets before layout"
        if lost:
            h["sizes_not_computed"] = lost
            first = next(row["why"] for row in table if "why" in row)
            why += f"; {lost} of {len(table)} sizes could not be simulated, first: {first}"
        return dict(h, stopped=why), guard, True
    ctx.log("  chosen", {k: v for k, v in params.items() if v != ctx.start.get(k)})
    h["physical"] = ph = _physical.build(ctx, d, params, limit)
    if not ph["ok"]:
        return dict(h, stopped=ph["why"]), guard, True
    ctx.log("  DRC 0/0, antenna 0, LVS match, extraction", ph["pex_consistency"])
    ckt = ctx.build(params)
    sch, net = d / f"{ckt['name']}_sch.spice", d / f"{ckt['name']}_pex.spice"
    h["wire_ff"] = _pex.wire_loads(net, ckt.get("netpairs", ()))
    with ThreadPoolExecutor(2) as ex:
        pre = ex.submit(_bench, ctx, d, "before", sch, ctx.point)
        post = ex.submit(_bench, ctx, d, "after", net, ctx.point)
        h["before_layout"], h["after_layout"] = pre.result(), post.result()
    ctx.log("  before layout:", _short(h["before_layout"]))
    ctx.log("  after layout: ", _short(h["after_layout"]))
    good = _met(h["after_layout"])
    if good and ctx.circuit.verify:
        h["verify"], guard = ctx.circuit.verify(ctx, d / "verify", net, guard)
        ctx.log("  verify:", _short(h["verify"]))
        good = _met(h["verify"])
    elif ctx.circuit.verify and "error" not in h["after_layout"]:
        left_out = h["after_layout"].setdefault("not_checked", [])
        if not any(x.startswith("random device mismatch") for x in left_out):
            left_out.append("random device mismatch (a target was not met before)")
    if good:
        h["corners"] = _run_corners(ctx, d, net)
        good = all(x["met"] for x in h["corners"].values() if x["judge"] != "report")
    h["met"] = good
    if not good:
        try:
            guard = ctx.circuit.learn(ctx, guard, dict(h, folder=d))
        except SimulationError as e:  # the next round starts from what was known before
            ctx.log("  learning from this round failed:", e)
    return h, guard, good


def run_flow(frozen: str | Path, run_dir: str | Path, *, jobs: int = 2) -> Result:
    """Design one circuit from frozen requirements. Planted faults are part of every run.

    Writes run_dir/result.json and returns it. Nothing is claimed that is not in that file.
    """
    req, run_dir, ctx, tools = _open(frozen, run_dir, jobs)
    limit = req.data.get("checks", {}).get("pex_c_agreement_max", PEX_LIMIT)
    t0, start, rounds, guard = time.time(), time.strftime("%Y-%m-%dT%H:%M:%S%z"), [], {}
    ctx.log(req.name, "requirements", req.sha256[:12], tools.versions)
    for k in range(1, ctx.search["max_rounds"] + 1):
        ctx.log("round", k)
        h, guard, final = _run_round(ctx, run_dir / f"round{k}", guard, limit)
        rounds.append(dict(round=k, **h))
        if final:
            break
    last = rounds[-1]
    faults = None
    if last["params"] and last.get("physical", {}).get("ok"):
        ctx.log("planted faults")
        faults = _physical.plant_faults(ctx, run_dir / "faults", last["params"])
    if "corners" not in last and last.get("after_layout"):  # a miss still shows its corners
        d = run_dir / f"round{last['round']}"
        last["corners"] = _run_corners(ctx, d, d / f"{ctx.circuit.name}_pex.spice")
    r = _assemble(req, ctx, rounds, faults, tools, limit)
    if ctx.circuit.sweep and last.get("after_layout"):
        ctx.log("tuning curves, before and after layout (some minutes without output)")
        d = run_dir / f"round{last['round']}"
        for tag, net in (("before", "sch"), ("after", "pex")):
            f = d / f"{ctx.circuit.name}_{net}.spice"
            r[f"{tag}_layout"].update(_sweep(ctx, d, f"{tag}_curve", f, ctx.point))
    r.update(
        start=start, end=time.strftime("%Y-%m-%dT%H:%M:%S%z"), runtime_s=round(time.time() - t0)
    )
    (run_dir / "result.json").write_text(
        json.dumps(r, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    ctx.log(describe(r))
    return Result(r)


def _assemble(req, ctx, rounds, faults, tools, limit) -> dict:
    last = rounds[-1]
    ph, after = last.get("physical"), last.get("after_layout")
    drc, lvs, antenna = (ph["drc"], ph["lvs"], ph["antenna"]) if ph else (None, None, None)
    targets = [*after["checks"], *last.get("verify", {}).get("checks", [])] if after else []
    blank = dict(checks=None, met=False, values_met=False)
    r = dict(
        schema=SCHEMA,
        name=req.name,
        circuit=req.circuit,
        pdk=req.pdk,
        requirements_sha256=req.sha256,
        toolchain=tools.versions,
        conditions=req.conditions,
        targets=targets,
        before_layout=last.get("before_layout"),
        after_layout=after,
        verify=last.get("verify"),
        corners=last.get("corners") or {c["name"]: dict(c, **blank) for c in ctx.corners},
        checks=dict(
            magic_version=dict(
                required=".".join(map(str, ctx.pdk.min_magic)),
                found=tools.versions["magic"],
                ok=tools.ok,
            ),
            drc=drc
            and dict(
                magic=drc["magic"]["count"],
                klayout=drc["klayout"]["count"],
                klayout_rules_run=drc["klayout"]["rules_run"],
                ok=drc["ok"],
            ),
            antenna=antenna and dict(magic=antenna["count"], ok=antenna["ok"]),
            lvs=lvs and dict(ok=lvs["match"], **{k: v for k, v in lvs.items() if k != "match"}),
            pex_consistency=(ph or {}).get("pex_consistency"),
            planted_faults=faults,
        ),
        rounds=rounds,
        final_round=last["round"],
        params=last["params"],
        stopped=last.get("stopped"),
        sizes_not_computed=last.get("sizes_not_computed", 0),
    )
    r["verdict"], r["reason"] = judge(r)
    return r


def run_faults(frozen: str | Path, run_dir: str | Path, *, jobs: int = 2) -> dict:
    """Only the planted faults, on the start sizes: a quick test of the checkers themselves."""
    _, run_dir, ctx, _ = _open(frozen, run_dir, jobs)
    r = _physical.plant_faults(ctx, run_dir / "faults", ctx.start)
    (run_dir / "faults.json").write_text(json.dumps(r, indent=1) + "\n")
    return r
