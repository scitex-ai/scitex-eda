"""Write the results table into README.md from run folders.

    python scripts/results_table.py RUNS_DIR

Every number is read from result.json. Nothing is typed by hand.
"""

import json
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


def cell(checks) -> str:
    shown = [c for c in checks if c["name"] != "bit errors" or c["value"]]
    text = []
    for c in shown[:2]:
        value = "-" if c["value"] is None else f"{c['value']:.4g} {c['unit']}"
        text.append(value if c["met"] else f"**{value} (missed)**")
    return ", ".join(text)


def corner(x) -> str:
    note = " (fixed control voltage; target is inside the tuning range)"
    return cell(x["checks"]) + (note if x["judge"] == "tuning_range" and x["met"] else "")


def limits(checks) -> str:
    text = []
    for c in [c for c in checks if c["name"] != "bit errors"][:2]:
        lim = c["limit"]
        lim = "{:.4g} to {:.4g}".format(*lim) if c["op"] == "within" else f"{c['op']} {lim:.4g}"
        text.append(f"{c['name']} {lim} {c['unit']}")
    return ", ".join(text)


def main(runs: Path) -> None:
    lines = [
        "| Requirement | Target | 27 °C, 1.8 V | slow: 100 °C, 1.62 V | fast: −40 °C, 1.98 V | DRC, LVS, faults |",
        "|---|---|---|---|---|---|",
    ]
    for title, names in GROUPS:
        lines.append(f"| **{title}** | | | | | |")
        for n in names:
            r = json.loads((runs / n / "result.json").read_text())
            if not r.get("after_layout"):
                lines.append(f"| {n} | | no size found | | | |")
                continue
            c, after = r["checks"], r["after_layout"]["checks"]
            ok = all(
                c[k] and c[k]["ok"] for k in ("drc", "lvs", "pex_consistency", "planted_faults")
            )
            x = r["corners"]
            row = (
                n,
                limits(after),
                cell(after),
                corner(x["slow"]),
                corner(x["fast"]),
                "ok" if ok else "**not ok**",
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
