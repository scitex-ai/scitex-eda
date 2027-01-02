"""KLayout: the PDK's own design-rule deck as a second, independent checker."""

from __future__ import annotations

import collections
import re
from pathlib import Path

from ._run import ProgramError, run


def read_drc(report: Path, min_rules: int) -> dict:
    """Error count, histogram and number of rules evaluated. count is None when the deck did not run."""
    if not report.exists():
        return dict(count=None, rules={}, rules_run=0)
    head, sep, items = report.read_text().partition("<items>")
    rules_run = head.count("<category>")
    if not sep or rules_run < min_rules:
        return dict(count=None, rules={}, rules_run=rules_run)
    hist = collections.Counter(re.findall(r"<category>(.*?)</category>", items, re.S))
    return dict(count=sum(hist.values()), rules=dict(hist), rules_run=rules_run)


def drc(tc, pdk, d: Path, name: str) -> dict:
    """Run the deck on the GDS. A KLayout without Ruby cannot; that is reported as "not run"."""
    report = d / "drc_klayout.lyrdb"
    report.unlink(missing_ok=True)
    args = dict(input=d / f"{name}.gds", top_cell=name, report=report, **pdk.klayout_switches)
    cmd = [tc.klayout, "-b", "-r", pdk.klayout_deck(tc)]
    for k, v in args.items():
        cmd += ["-rd", f"{k}={v}"]
    try:
        run(cmd, d, "2_drc_klayout.log", env=pdk.env(tc))
    except ProgramError:  # its report may be cut: that is "not run", never "no errors"
        report.unlink(missing_ok=True)
    return read_drc(report, pdk.klayout_min_rules)
