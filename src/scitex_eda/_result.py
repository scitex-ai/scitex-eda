"""Result file: verdict, table, and a re-check that reads the tools' own reports again."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from . import _pex
from ._physical import judge_faults
from ._requirements import RequirementsError, load_frozen
from ._tools import _klayout, _magic, _netgen

SCHEMA = "scitex-eda/result/v1"


class ResultError(ValueError):
    """The result file is incomplete: without conditions or corners nothing may be claimed."""


@dataclass(frozen=True)
class Result:
    data: dict

    @property
    def verdict(self) -> str:
        return self.data["verdict"]

    @property
    def ok(self) -> bool:
        return self.verdict == "pass"

    def __str__(self) -> str:
        return describe(self.data)


@dataclass
class VerifyReport:
    ok: bool = False
    verdict: str = ""
    problems: list[str] = field(default_factory=list)


def judge(r: dict) -> tuple[str, str]:
    """(verdict, reason). "pass" needs every target met, every judged corner met and every check ok.

    "fail" needs a value that was computed and missed. When only unfinished simulations stand between the
    circuit and a pass, the verdict is "incomplete".
    """
    c = r["checks"]
    not_run = [k for k, v in c.items() if v is None or v.get("ok") is None]
    failed = [k for k, v in c.items() if v is not None and v.get("ok") is False]
    open_ = [t for t in r["targets"] if not t["met"]]
    missed = [t["name"] for t in open_ if not t.get("not_computed")]
    judged = {n: x for n, x in r["corners"].items() if x["judge"] != "report" and not x["met"]}
    corner = [n for n, x in judged.items() if not x.get("not_computed")]
    lost = [f"{t['name']} at the standard condition" for t in open_ if t.get("not_computed")]
    lost += [f"judged corner {n}" for n, x in judged.items() if x.get("not_computed")]
    also = "; not computed: " + ", ".join(lost) if lost else ""
    if failed:
        return "fail", "check failed: " + ", ".join(failed)
    if r.get("stopped"):
        return "incomplete" if r.get("sizes_not_computed") else "fail", r["stopped"]
    if missed or not r["targets"]:
        return "fail", "target missed at the standard condition: " + ", ".join(missed) + also
    if corner:
        return "fail", "target missed at judged corner: " + ", ".join(corner) + also
    if lost:
        return "incomplete", "not computed, a simulation did not finish: " + ", ".join(lost)
    if not_run:
        return "incomplete", "check not run: " + ", ".join(not_run)
    return "pass", "every target, judged corner and check is met"


def load_result(path: str | Path) -> Result:
    """Read result.json (or a run folder) and refuse one without conditions or corners."""
    path = Path(path)
    f = path / "result.json" if path.is_dir() else path
    data = json.loads(f.read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA:
        raise ResultError(f"{f} is not a scitex-eda result")
    missing = [k for k in ("conditions", "corners", "checks", "targets") if k not in data]
    if missing or not data["conditions"] or not data["corners"]:
        raise ResultError(f"{f} has no {', '.join(missing) or 'conditions or corners'}")
    return Result(data)


def _number(v):
    return "not measurable" if v is None else f"{v:.4g}" if isinstance(v, float) else str(v)


def _values(checks) -> str:
    return ", ".join(
        f"{c['name']} not computed"
        if c.get("not_computed")
        else f"{c['name']} {_number(c['value'])} {c['unit']}".rstrip()
        for c in checks
    )


def _word(checks) -> str:
    if all(c["met"] for c in checks):
        return "met"
    return (
        "MISSED"
        if any(not c["met"] and not c.get("not_computed") for c in checks)
        else "NOT COMPUTED"
    )


def _point(p) -> str:
    return f"{p['corner']} {p['temp_c']:g} C {p['vdd_v']:g} V"


def _corner(x) -> str:
    if x.get("checks") is None:
        return "not measured"
    if x["judge"] == "tuning_range":  # the value alone is not judged, only what it can be tuned to
        seen = [f for f in x["curve_mhz"].values() if f]
        span = f"tuning range {min(seen):.4g} to {max(seen):.4g} MHz" if seen else "no oscillation"
        inside = "target inside, met" if x["covers_target"] else "target NOT inside, MISSED"
        if x.get("not_computed"):
            inside = "the curve has holes, NOT COMPUTED"
        return f"{_values(x['checks'])} at the standard control voltage; {span}: {inside}"
    text = f"{_values(x['checks'])} {_word(x['checks'])}"
    if "covers_target" in x:
        covers = "not computed" if x.get("curve_not_computed") else "does NOT cover"
        text += "; tuning range " + ("covers" if x["covers_target"] else covers)
    return text


def _drawn(r) -> str:
    v = r.get("verify") or {}
    if not v.get("checks"):
        return ""
    return f"{_values(v['checks'])} in {v['runs']} draws, {_word(v['checks'])}"


def _skipped(r) -> str:
    return "; ".join((r.get("after_layout") or {}).get("not_checked") or [])


def describe(r: dict) -> str:
    """The verdict in one block. It always names the conditions and every corner."""
    text = [f"{r['name']} ({r['circuit']}, {r['pdk']}): {r['verdict'].upper()}, {r['reason']}"]
    after = _values(r["after_layout"]["checks"]) if r.get("after_layout") else "not measured"
    text.append(f"  at {_point(r['conditions'])}: {after}")
    for n, x in r["corners"].items():
        text.append(f"  at {_point(x)} ({n}, {x['judge']}): {_corner(x)}")
    if _drawn(r):
        text.append(f"  random device mismatch, standard condition only: {_drawn(r)}")
    if _skipped(r):
        text.append(f"  not checked: {_skipped(r)}")
    return "\n".join(text)


COLUMNS = (
    "Circuit", "DRC Magic / KLayout", "Antenna", "LVS", "C with / without R (fF)", "Before layout",
    "After layout", "Random mismatch", "Corners", "Planted faults", "Rounds", "Not checked", "Verdict",
)  # fmt: skip


def render_table(run_dirs, fmt: str = "markdown") -> str:
    """One row per run folder. Corner values stand beside every verdict."""
    rows = []
    for d in run_dirs:
        r = load_result(d).data
        c = r["checks"]
        drc, antenna, lvs, pex, planted = (
            c.get(k) or {} for k in ("drc", "antenna", "lvs", "pex_consistency", "planted_faults")
        )
        corners = "; ".join(f"{_point(x)}: {_corner(x)}" for x in r["corners"].values())
        rows.append(
            [
                r["name"],
                f"{drc.get('magic', '-')} / {drc.get('klayout', '-')}",
                str(antenna.get("magic", "not run")),
                "match" if lvs.get("ok") else "no match",
                f"{pex.get('with_r_ff', '-')} / {pex.get('without_r_ff', '-')}",
                _values(r["before_layout"]["checks"]) if r.get("before_layout") else "-",
                _values(r["after_layout"]["checks"]) if r.get("after_layout") else "-",
                _drawn(r) or "-",
                corners,
                "all found" if planted.get("ok") else "NOT all found" if planted else "not run",
                str(len(r["rounds"])),
                _skipped(r) or "-",
                f"{r['verdict']} at {_point(r['conditions'])}",
            ]
        )
    if fmt == "json":
        return json.dumps([dict(zip(COLUMNS, x)) for x in rows], indent=1, ensure_ascii=False)
    if fmt != "markdown":
        raise ValueError(f"unknown format {fmt!r}")
    lines = [COLUMNS, ["---"] * len(COLUMNS), *rows]
    return "\n".join("| " + " | ".join(x) + " |" for x in lines)


def verify_result(run_dir: str | Path) -> VerifyReport:
    """Read the tool reports of the final round and of the faults again and judge once more."""
    run_dir, p = Path(run_dir), []
    r = load_result(run_dir).data
    try:
        req = load_frozen(run_dir / "requirements.lock.json")
        if req.sha256 != r["requirements_sha256"]:
            p.append("the result belongs to other requirements")
        for k in ("conditions", "circuit", "pdk", "name"):
            if r[k] != req.data[k]:
                p.append(f"{k} in the result differs from the frozen requirements")
    except (RequirementsError, FileNotFoundError) as e:
        p.append(str(e))
    if r.get("final_round"):
        d, name = run_dir / f"round{r['final_round']}", r["circuit"]
        p += _recheck(d, name, r["checks"])
    faults = r["checks"].get("planted_faults")
    if faults:
        p += _recheck_faults(run_dir / "faults", faults)
    for t in r["targets"]:
        value, lim = t["value"], t["limit"]
        met = value is not None and (
            lim[0] <= value <= lim[1]
            if t["op"] == "within"
            else value <= lim
            if t["op"] == "<="
            else value >= lim
        )
        if met != t["met"]:
            p.append(f"target {t['name']}: stored judgement is wrong")
    verdict, _ = judge(r)
    if verdict != r["verdict"]:
        p.append(f"stored verdict {r['verdict']!r}, judged again {verdict!r}")
    return VerifyReport(ok=not p, verdict=verdict, problems=p)


def _recheck(d: Path, name: str, checks: dict) -> list[str]:
    p = []
    if checks.get("drc"):
        again = _magic.read_drc(d / "drc_magic.rpt")["count"]
        if again != checks["drc"]["magic"]:
            p.append(f"Magic report says {again} errors, result says {checks['drc']['magic']}")
        ran = checks["drc"]["klayout_rules_run"]
        again = _klayout.read_drc(d / "drc_klayout.lyrdb", max(ran, 1))["count"]
        if again != checks["drc"]["klayout"]:
            p.append(f"KLayout report says {again} errors, result says {checks['drc']['klayout']}")
    if checks.get("antenna"):
        again = _magic.read_antenna(d / "antenna_magic.rpt")["count"]
        if again != checks["antenna"]["magic"]:
            p.append(f"antenna report says {again}, result says {checks['antenna']['magic']}")
    if checks.get("lvs") and _netgen.read_lvs(d / "lvs.rpt")["match"] != checks["lvs"]["ok"]:
        p.append("netgen report and result disagree")
    pex = checks.get("pex_consistency")
    if pex:
        files = d / f"{name}_pex.spice", d / f"{name}_conly.spice"
        if not all(f.exists() for f in files):
            p.append("extracted netlists are missing")
        elif _pex.compare_extractions(*files, pex["limit"])["with_r_ff"] != pex["with_r_ff"]:
            p.append("extracted netlists and result disagree")
    return p


def _recheck_faults(d: Path, faults: dict) -> list[str]:
    p = []
    for kind in ("open", "short", "wrong_width_netlist"):
        if _netgen.read_lvs(d / kind / "lvs.rpt")["match"]:
            p.append(f"planted fault {kind}: netgen report says match")
    if _magic.read_drc(d / "narrow/drc_magic.rpt")["count"] != faults["narrow"]["magic"]:
        p.append("planted fault narrow: Magic report and result disagree")
    if "antenna" in faults:
        again = _magic.read_antenna(d / "antenna/antenna_magic.rpt")["count"]
        if again != faults["antenna"]["magic"]:
            p.append("planted fault antenna: Magic report and result disagree")
    if judge_faults(faults) != faults["ok"]:
        p.append("planted faults: stored judgement is wrong")
    return p
