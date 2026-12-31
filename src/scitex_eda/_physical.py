"""Layout, both design-rule checks, layout versus schematic, extraction; and the planted faults."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from . import _pex
from ._tools import _klayout, _magic, _netgen

LAYOUT_FAULTS = ("narrow", "open", "short")


def _draw(ctx, d: Path, ckt, fault=None):
    commands, info = ctx.layout.generate(ckt, fault)
    _magic.write_gds(ctx.sim.tc, ctx.pdk, d, ckt["name"], commands)
    return info


def _drc(ctx, d, name):
    m, k = _magic.drc(ctx.sim.tc, ctx.pdk, d, name), _klayout.drc(ctx.sim.tc, ctx.pdk, d, name)
    return dict(magic=m, klayout=k, ok=m["count"] == 0 and k["count"] == 0)


def _antenna(ctx, d, name):
    r = _magic.antenna(ctx.sim.tc, ctx.pdk, d, name)
    return dict(r, ok=r["count"] == 0)


def _lvs(ctx, d, ckt, schematic=None):
    text = schematic or ctx.layout.netlist(ckt)
    n = ctx.layout.device_count(ckt)
    return _netgen.lvs(ctx.sim.tc, ctx.pdk, d, ckt["name"], text, n)


def build(ctx, d: Path, params, limit) -> dict:
    """Draw and check one size. Extraction only runs on a layout that passes all checks."""
    d.mkdir(parents=True, exist_ok=True)
    ckt, tc = ctx.build(params), ctx.sim.tc
    name = ckt["name"]
    r = dict(layout=_draw(ctx, d, ckt), drc=_drc(ctx, d, name), lvs=_lvs(ctx, d, ckt))
    r["antenna"] = _antenna(ctx, d, name)
    r["ok"] = r["drc"]["ok"] and r["antenna"]["ok"] and r["lvs"]["match"]
    if not r["ok"]:
        return dict(r, why="design-rule check, antenna check or layout versus schematic failed")
    rc = _magic.extract_rc(tc, ctx.pdk, d, name)
    r["pex"] = _magic.summarize_netlist(rc, ctx.pdk.fet)
    if r["pex"]["fets"] != r["lvs"]["devices_expected"]:
        return dict(r, ok=False, why="the extracted netlist lost devices")
    c = _magic.extract_c(tc, ctx.pdk, d, name)
    r["pex_consistency"] = _pex.compare_extractions(rc, c, limit)
    if not r["pex_consistency"]["ok"]:
        return dict(r, ok=False, why="extraction with and without resistors disagrees")
    return r


def widen_first_device(netlist: str) -> str:
    """The schematic with one transistor 20 % wider: LVS has to notice."""
    lines, done = [], False
    for line in netlist.splitlines():
        if not done and line.startswith("XM0 "):
            line = re.sub(r"\bw=([\d.]+)", lambda m: f"w={float(m[1]) * 1.2:g}", line)
            done = True
        lines.append(line)
    if not done:
        raise ValueError("no device XM0 in the netlist")
    return "\n".join(lines) + "\n"


def plant_faults(ctx, d0: Path, params) -> dict:
    """Five deliberate errors through the same checkers. ok only if every one is found."""
    ckt, res = ctx.build(params), {}
    name = ckt["name"]
    for kind in LAYOUT_FAULTS:
        d = d0 / kind
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
        _draw(ctx, d, ckt, kind)
        drc, lvs = _drc(ctx, d, name), _lvs(ctx, d, ckt)
        res[kind] = dict(
            magic=drc["magic"]["count"],
            klayout=drc["klayout"]["count"],
            klayout_rules=drc["klayout"]["rules"],
            lvs_match=lvs["match"],
            lvs_final=lvs["final"],
        )
        ctx.log("  planted", kind, {k: res[kind][k] for k in ("magic", "klayout", "lvs_match")})
    d = d0 / "wrong_width_netlist"
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    _draw(ctx, d, ckt)
    lvs = _lvs(ctx, d, ckt, widen_first_device(ctx.layout.netlist(ckt)))
    res["wrong_width_netlist"] = dict(
        lvs_match=lvs["match"], lvs_final=lvs["final"], flags=lvs["flags"]
    )
    ctx.log("  planted wrong_width_netlist", dict(lvs_match=lvs["match"]))
    d = d0 / "antenna"
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    _magic.write_gds(ctx.sim.tc, ctx.pdk, d, "antenna_fault", list(ctx.pdk.antenna_fault))
    res["antenna"] = dict(magic=_magic.antenna(ctx.sim.tc, ctx.pdk, d, "antenna_fault")["count"])
    ctx.log("  planted antenna", res["antenna"])
    return dict(res, ok=judge_faults(res))


def judge_faults(res: dict) -> bool:
    """The thin wire must be found by both rule checkers, the big wire on a gate by the antenna
    check, the other three by LVS with a verdict of its own. Runs before 0.2.0 have no antenna check."""
    thin = res["narrow"]
    found = (thin["magic"] or 0) > 0 and (thin["klayout"] or 0) > 0
    if "antenna" in res:
        found = found and (res["antenna"]["magic"] or 0) > 0
    rest = [res[k] for k in ("open", "short", "wrong_width_netlist")]
    return found and all(not r["lvs_match"] and r["lvs_final"] != "none" for r in rest)
