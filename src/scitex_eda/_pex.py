"""Cross-check of the extraction: total wire capacitance with and without resistors has to agree.

Nothing is ever scaled. A disagreement stops the flow, because every later number would rest on it.
"""

from __future__ import annotations

import collections
import re
from pathlib import Path

from ._requirements import PEX_LIMIT
from ._tools._magic import FEMTO

CAP = re.compile(r"^C\d+ (\S+) (\S+) ([\d.e+-]+)([afp]?)\s*$")


def _net(node: str) -> str:
    """Resistor sub-nodes (net.t1, net.n2) belong to their net."""
    return re.split(r"\.[nt]\d+$", node)[0]


def sum_net_capacitance(path: str | Path) -> dict[str, float]:
    """Net -> capacitance to all other nets, in fF."""
    total = collections.Counter()
    for line in Path(path).read_text().splitlines():
        m = CAP.match(line)
        if m and _net(m[1]) != _net(m[2]):
            for n in (_net(m[1]), _net(m[2])):
                total[n] += float(m[3]) * FEMTO[m[4]]
    return dict(total)


def compare_extractions(with_r: str | Path, without_r: str | Path, limit=PEX_LIMIT) -> dict:
    """Total capacitance of two extracted netlists of the same layout."""
    a, b = sum_net_capacitance(with_r), sum_net_capacitance(without_r)
    ta, tb = sum(a.values()) / 2, sum(b.values()) / 2
    worst = max(((abs(a.get(n, 0) - b[n]) / b[n], n) for n in b if b[n] > 1), default=(0, "-"))
    return dict(
        ok=tb > 0 and abs(ta / tb - 1) <= limit,
        limit=limit,
        with_r_ff=round(ta, 2),
        without_r_ff=round(tb, 2),
        diff_pct=round(100 * (ta / tb - 1), 2) if tb else None,
        worst_net=worst[1],
        worst_net_diff_pct=round(100 * worst[0], 1),
    )


def wire_loads(with_r: str | Path, net_pairs=()) -> dict[str, float]:
    """Capacitance per signal net for the next sizing round. Symmetric nets get their mean."""
    c = {n: round(v, 3) for n, v in sum_net_capacitance(with_r).items() if n not in ("vss", "vdd")}
    for a, b in net_pairs:
        if a in c and b in c:
            c[a] = c[b] = round((c[a] + c[b]) / 2, 3)
    return c
