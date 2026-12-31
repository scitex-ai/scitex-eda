"""Requirements file: load, validate, freeze. A frozen file carries its own hash and is never edited."""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

import yaml

from ._circuits import get_circuit
from ._pdk import get_pdk

SCHEMA = "scitex-eda/requirements/v1"
FROZEN = "scitex-eda/frozen-requirements/v1"
POINT = ("corner", "temp_c", "vdd_v")
JUDGES = ("target", "tuning_range", "report")
PEX_LIMIT = 0.05
SEARCH = dict(max_rounds=5, vctl_sweep_v=None, wire_guess_ff=None, mismatch_runs=40)


class RequirementsError(ValueError):
    """The requirements file is incomplete, has unknown keys, or was changed after freezing."""


@dataclass(frozen=True)
class Requirements:
    data: dict
    sha256: str
    path: Path | None = None

    def __getattr__(self, key):
        try:
            return self.data[key]
        except KeyError:
            raise AttributeError(key) from None


def compute_hash(data: dict) -> str:
    """SHA-256 of the requirements in one canonical form, independent of layout and key order."""
    text = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def _keys(problems, where, got, need, optional=()):
    if not isinstance(got, dict):
        problems.append(f"{where}: expected a table of keys")
        return False
    problems += [f"{where}: missing {k!r}" for k in need if k not in got]
    problems += [f"{where}: unknown {k!r}" for k in got if k not in need and k not in optional]
    return True


def _numbers(problems, where, table):
    for k, v in table.items():
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            problems.append(f"{where}: {k!r} must be a number, got {v!r}")
        elif not math.isfinite(v):
            problems.append(f"{where}: {k!r} must be finite")


def validate(data: dict) -> list[str]:
    """Every problem found, empty when the file can be used."""
    p: list[str] = []
    need = ("schema", "name", "circuit", "pdk", "targets", "conditions", "corners")
    if not _keys(p, "file", data, need, ("start", "search", "checks", "description")):
        return p
    if data.get("schema") != SCHEMA:
        p.append(f"schema must be {SCHEMA!r}")
    try:
        cir, pdk = get_circuit(data.get("circuit")), get_pdk(data.get("pdk"))
    except KeyError as e:
        return [*p, e.args[0]]
    name = str(data.get("name", ""))
    if not name or not all(c.isalnum() or c in "_-." for c in name):
        p.append("name: use letters, digits, '_', '-' and '.' only")
    if _keys(p, "targets", data.get("targets"), tuple(cir.targets), tuple(cir.optional_targets)):
        _numbers(p, "targets", data["targets"])
        for k in cir.optional_targets:
            v = data["targets"].get(k, 1)
            if isinstance(v, (int, float)) and not v > 0:
                p.append(f"targets: {k!r} must be larger than 0")
    cond = data.get("conditions")
    if _keys(p, "conditions", cond, (*cir.conditions, *POINT)):
        _numbers(p, "conditions", {k: v for k, v in cond.items() if k != "corner"})
        if cond.get("corner") not in pdk.corners:
            p.append(f"conditions: corner must be one of {', '.join(pdk.corners)}")
    _corners(p, data.get("corners"), cir, pdk)
    if _keys(p, "start", data.get("start", {}), (), tuple(cir.start)):
        pass
    search = data.get("search", {})
    if _keys(p, "search", search, (), tuple(SEARCH)) and not 1 <= search.get("max_rounds", 5) <= 20:
        p.append("search: max_rounds must be 1 to 20")
    runs = search.get("mismatch_runs", 1) if isinstance(search, dict) else 1
    if isinstance(runs, bool) or not isinstance(runs, int) or runs < 1:
        p.append("search: mismatch_runs must be a whole number of at least 1")
    checks = data.get("checks", {})
    if _keys(p, "checks", checks, (), ("pex_c_agreement_max",)):
        if not 0 < checks.get("pex_c_agreement_max", PEX_LIMIT) <= PEX_LIMIT:
            p.append(f"checks: pex_c_agreement_max may be stricter than {PEX_LIMIT}, never looser")
    if not p and cir.problems:  # only on a complete file with numbers
        p += cir.problems(data)
    return p


def _corners(p, corners, cir, pdk):
    if not isinstance(corners, list) or not corners:
        p.append("corners: at least one further condition has to be reported")
        return
    seen = set()
    for i, c in enumerate(corners):
        where = f"corners[{i}]"
        if not _keys(p, where, c, ("name", *POINT, "judge")):
            continue
        _numbers(p, where, {k: c[k] for k in ("temp_c", "vdd_v") if k in c})
        if c.get("corner") not in pdk.corners:
            p.append(f"{where}: corner must be one of {', '.join(pdk.corners)}")
        if c.get("judge") not in JUDGES:
            p.append(f"{where}: judge must be one of {', '.join(JUDGES)}")
        if c.get("judge") == "tuning_range" and cir.sweep is None:
            p.append(f"{where}: {cir.name} has no tuning range")
        if c.get("name") in seen or c.get("name") == "standard":
            p.append(f"{where}: name {c['name']!r} is used twice or reserved")
        seen.add(c.get("name"))


def load_requirements(path: str | Path) -> Requirements:
    """Read and validate a YAML or JSON requirements file."""
    path = Path(path)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    problems = validate(data) if isinstance(data, dict) else ["file: expected a table of keys"]
    if problems:
        raise RequirementsError(f"{path}: " + "; ".join(problems))
    return Requirements(data, compute_hash(data), path)


def freeze_requirements(path: str | Path, out: str | Path | None = None) -> Requirements:
    """Write the frozen form with its SHA-256. An existing file with other content is not overwritten."""
    req = load_requirements(path)
    out = Path(out) if out else Path(path).with_suffix(".lock.json")
    text = json.dumps(
        dict(schema=FROZEN, sha256=req.sha256, requirements=req.data),
        indent=1,
        ensure_ascii=False,
    )
    if out.exists() and out.read_text(encoding="utf-8") != text + "\n":
        raise RequirementsError(
            f"{out} exists with other content: a changed requirement needs a new file name"
        )
    out.write_text(text + "\n", encoding="utf-8")
    return Requirements(req.data, req.sha256, out)


def load_frozen(path: str | Path) -> Requirements:
    """Read a frozen file and refuse it when the content no longer matches its hash."""
    path = Path(path)
    box = json.loads(path.read_text(encoding="utf-8"))
    if box.get("schema") != FROZEN:
        raise RequirementsError(f"{path} is not frozen: run 'scitex-eda requirements freeze' first")
    if compute_hash(box["requirements"]) != box["sha256"]:
        raise RequirementsError(f"{path} was changed after freezing")
    problems = validate(box["requirements"])
    if problems:
        raise RequirementsError(f"{path}: " + "; ".join(problems))
    return Requirements(box["requirements"], box["sha256"], path)
