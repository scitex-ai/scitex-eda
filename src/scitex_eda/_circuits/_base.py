"""What a circuit gives the flow, and what the flow gives a circuit."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Circuit:
    """One circuit type. The keys of targets, conditions and start are checked exactly.
    An optional target is judged when the requirements name it. Otherwise the result says it was not checked.

    topology(params, l_min)        -> device description for the layout generator
    size(ctx, folder, guard)       -> (params or None, guard, table of tries)
    learn(ctx, guard, round)       -> stricter guard after a miss, from the extracted layout
    bench(sim, d, tag, netlist, targets, conditions, point) -> values and "checks"
    verify(ctx, folder, netlist, guard) -> (values with "checks", guard) after the bench passed
    problems(requirements) -> texts, for values the bench could not judge in a meaningful way
    sweep(sim, d, tag, netlist, targets, conditions, point, vctl, jobs) -> tuning curve
    """

    name: str
    layout: str
    targets: dict[str, str]
    conditions: dict[str, str]
    start: dict
    topology: Callable
    size: Callable
    learn: Callable
    bench: Callable
    verify: Callable | None = None
    sweep: Callable | None = None
    optional_targets: dict[str, str] = field(default_factory=dict)
    problems: Callable | None = None


@dataclass
class Context:
    """Everything a circuit may use while it is being sized."""

    circuit: Circuit
    pdk: object
    sim: object
    targets: dict
    conditions: dict
    start: dict
    point: dict  # the standard condition: corner, temp_c, vdd_v
    corners: list[dict]  # further conditions, each with "judge"
    search: dict
    jobs: int = 2
    log: Callable = print
    notes: list[str] = field(default_factory=list)

    @property
    def layout(self):
        return self.pdk.layouts[self.circuit.layout]

    @property
    def judged(self) -> list[dict]:
        """Corners at which every target has to be met."""
        return [c for c in self.corners if c["judge"] == "target"]

    def build(self, params):
        return self.circuit.topology(params, self.pdk.l_min)

    def netlist(self, params, wire=None):
        return self.layout.netlist(self.build(params), wire)
