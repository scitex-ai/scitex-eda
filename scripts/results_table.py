"""Write the results table into README.md from run folders.

    python scripts/results_table.py RUNS_DIR

Every number is read from result.json. Nothing is typed by hand.
"""

import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GROUPS = (
    ("Sized for the standard condition", ("vco_250MHz", "vco_400MHz", "tx_300mV", "tx_400mV",
     "rx_20mV", "rx_10mV", "charge_pump_100uA", "charge_pump_200uA")),
    ("Sized for all corners", ("tx_300mV_corners", "tx_400mV_corners", "rx_20mV_corners",
     "rx_10mV_corners", "charge_pump_100uA_corners", "charge_pump_200uA_corners")),
)  # fmt: skip

NAMES = {
    "mismatch": "up/down difference",
    "swing": "single-ended swing",
    "eye height": "differential eye",
}


OPTIONAL = ("pulse charge", "start-up", "mismatch yield")  # judged only when a file asks for them


def cell(checks) -> str:
    """The first two values, every optional one, and every miss."""
    text = []
    rows = [c for c in checks if c["name"] != "bit errors" or c["value"]]
    for c in [c for i, c in enumerate(rows) if i < 2 or c["name"] in OPTIONAL or not c["met"]]:
        value = "-" if c["value"] is None else f"{c['value']:.4g} {c['unit']}"
        text.append(value if c["met"] else f"**{value} (missed)**")
    return ", ".join(text)


def tuning(x) -> str:
    f = [mhz for v, mhz in x["curve_mhz"].items() if float(v) <= x["vdd_v"]]  # not above the supply
    return f"{x['f_mhz']:.4g} MHz, tunes {min(f):.0f} to {max(f):.0f} MHz"


def corner(x) -> str:
    """An oscillator is judged at the corners by its tuning range, everything else by its targets."""
    if x["judge"] == "tuning_range":
        return tuning(x) if x["met"] else f"**{tuning(x)} (missed)**"
    return cell(x["checks"])


def sigma(r) -> str:
    v = r.get("verify")
    if not v or not v["checks"]:
        return ""
    if v.get("sigma_mv") is None:  # a share of draws instead of a spread
        return ", " + cell(v["checks"])
    s, n = v["sigma_mv"], v["runs"]
    text = f"offset sigma {s:.1f} ± {s / math.sqrt(2 * (n - 1)):.1f} mV"
    return ", " + (text if all(c["met"] for c in v["checks"]) else f"**{text} (missed)**")


def limits(checks) -> str:
    text = []
    rows = [c for c in checks if c["name"] != "bit errors"]
    for c in [c for i, c in enumerate(rows) if i < 3 or c["name"] in OPTIONAL]:
        if c["name"] == "eye width":
            continue
        lim = c["limit"]
        lim = (
            "{:.4g} to {:.4g}".format(*lim)
            if c["op"] == "within"
            else f"≤ {lim:.4g}"
            if c["op"] == "<="
            else f"≥ {lim:.4g}"
        )
        text.append(f"{NAMES.get(c['name'], c['name'])} {lim} {c['unit']}")
    return ", ".join(text)


def target(r) -> str:
    rows = [*r["after_layout"]["checks"], *(r.get("verify") or {}).get("checks", [])]
    return limits([c for i, c in enumerate(rows) if i < 4 or c["name"] in OPTIONAL])


def main(runs: Path) -> None:
    lines = [
        "| Requirement | Target | Standard: tt, 27 °C, 1.8 V | Slow: ss, 100 °C, 1.62 V | Fast: ff, −40 °C, 1.98 V | Verdict |",
        "|---|---|---|---|---|---|",
    ]
    result = {n: json.loads((runs / n / "result.json").read_text()) for _, g in GROUPS for n in g}
    for title, names in GROUPS:
        lines.append(f"| **{title}** | | | | | |")
        for n in names:
            r = result[n]
            twin = result[n.removesuffix("_corners")]  # same targets, other judged conditions
            if not r.get("after_layout"):
                lines.append(f"| {n} | {target(twin)} | no size found | | | **fail** |")
                continue
            c, x = r["checks"], r["corners"]
            clean = all(
                c[k] and c[k]["ok"] for k in ("drc", "lvs", "pex_consistency", "planted_faults")
            )
            assert clean or r["verdict"] != "pass", n
            row = (
                n,
                target(r),
                cell(r["after_layout"]["checks"]) + sigma(r),
                corner(x["slow"]),
                corner(x["fast"]),
                "pass" if r["verdict"] == "pass" else "**fail**",
            )
            lines.append("| " + " | ".join(row) + " |")
    f = ROOT / "README.md"
    table = "\n".join(lines)
    text = re.sub(
        r"(<!-- results:start.*?-->\n).*?(<!-- results:end -->)",
        lambda m: m[1] + table + "\n" + m[2],
        f.read_text(),
        flags=re.S,
    )
    f.write_text(text)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
