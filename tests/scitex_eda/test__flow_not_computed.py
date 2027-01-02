"""A simulation that did not finish is "not computed" in the log, the verdict and the text. It is never a miss."""

from types import SimpleNamespace

import pytest

from scitex_eda._bench._common import check, not_computed
from scitex_eda._bench.charge_pump import measure_random
from scitex_eda._bench.ring_vco import sweep
from scitex_eda._bench.rx_slicer import measure_mismatch
from scitex_eda._flow import _run_corners, _run_round
from scitex_eda._result import describe, judge
from scitex_eda._tools._ngspice import SimulationError

STD = dict(corner="tt", temp_c=27, vdd_v=1.8)
SLOW = dict(name="slow", corner="ss", temp_c=100, vdd_v=1.62)
FAST = dict(name="fast", corner="ff", temp_c=-40, vdd_v=1.98)


def _bench(values):
    """A bench that gives one delay per process corner. None = the simulator breaks off there."""

    def bench(sim, d, tag, net, targets, cond, point):
        value = values[point["corner"]]
        if value is None:
            raise SimulationError("the simulation broke off at 1e-9")
        return dict(checks=[check("delay", value, "<=", 300, "ps")])

    return bench


def _result(slow, fast, judge_slow="target", standard=200):
    """The corners as the flow measures them, inside a result whose other parts are all good."""
    said = []
    corners = [dict(SLOW, judge=judge_slow), dict(FAST, judge="target")]
    bench = _bench(dict(ss=slow, ff=fast))
    ctx = SimpleNamespace(
        jobs=1, corners=corners, sim=None, targets={}, conditions={},
        circuit=SimpleNamespace(bench=bench, sweep=None),
        log=lambda *parts: said.append(" ".join(map(str, parts))),
    )  # fmt: skip
    target = check("delay", standard, "<=", 300, "ps")
    if standard is None:
        target = not_computed(target, "the simulation broke off")
    good = dict(ok=True)
    r = dict(
        name="r", circuit="c", pdk="p", conditions=STD, targets=[target],
        after_layout=dict(checks=[target]), corners=_run_corners(ctx, None, None),
        checks=dict(drc=good, lvs=good),
    )  # fmt: skip
    r["verdict"], r["reason"] = judge(r)
    return r, said


def test_one_broken_judged_corner_is_incomplete():
    # Arrange
    # Act
    r, _ = _result(slow=None, fast=200)
    # Assert
    assert (r["verdict"], "missed" in r["reason"], "slow" in r["reason"]) == (
        "incomplete",
        False,
        True,
    )


def test_log_names_a_broken_corner():
    # Arrange
    # Act
    _, said = _result(slow=None, fast=200)
    # Assert
    assert [x for x in said if x.startswith("  corner slow")] == [
        "  corner slow bench not computed not computed (target)"
    ]


def test_text_names_a_broken_corner():
    # Arrange
    r, _ = _result(slow=None, fast=200)
    # Act
    line = next(x for x in describe(r).splitlines() if "(slow, target)" in x)
    # Assert
    assert "NOT COMPUTED" in line and "MISSED" not in line


def test_a_computed_miss_stays_a_fail_beside_a_broken_corner():
    # Arrange
    # Act
    r, _ = _result(slow=None, fast=400)
    # Assert
    assert (r["verdict"], r["reason"]) == (
        "fail",
        "target missed at judged corner: fast; not computed: judged corner slow",
    )


def test_a_broken_corner_that_is_only_reported_does_not_change_a_pass():
    # Arrange
    r, _ = _result(slow=None, fast=200, judge_slow="report")
    # Act
    text = describe(r)
    # Assert
    assert r["verdict"] == "pass" and "NOT COMPUTED" in text


def test_a_broken_standard_condition_is_incomplete():
    # Arrange
    # Act
    r, _ = _result(slow=200, fast=200, standard=None)
    # Assert
    assert (r["verdict"], "missed" in r["reason"]) == ("incomplete", False)


def test_a_computed_miss_at_a_judged_corner_is_a_fail():
    # Arrange
    # Act
    r, _ = _result(slow=400, fast=200)
    # Assert
    assert r["verdict"] == "fail"


class Breaks:
    """A simulator that always breaks off."""

    def run(self, *a, **k):
        raise SimulationError("the simulation broke off")


def _netlist(folder, name, ports):
    f = folder / f"{name}.spice"
    f.write_text(f".subckt {name} {ports}\n.ends\n")
    return f


def test_a_broken_tuning_curve_is_not_a_missing_oscillation(tmp_path):
    # Arrange
    net = _netlist(tmp_path, "ring_vco", "vctl out vdd vss")
    # Act
    r = sweep(Breaks(), tmp_path, "s", net, dict(f_mhz=400), dict(load_ff=5), STD, [0.9], 1)
    # Assert
    assert list(r["curve_not_computed"]) == ["0.9"]


def test_broken_offset_draws_are_not_a_missed_sigma(tmp_path):
    # Arrange
    net = _netlist(tmp_path, "rx_slicer", "inp inn clk q qb vdd vss")
    cond = dict(vcm_v=1.65, load_ff=20, clk_rise_ps=50)
    targets = dict(rate_gbps=1, sigma_offset_max_mv=6)
    # Act
    r = measure_mismatch(Breaks(), tmp_path, net, targets, cond, STD, runs=3, jobs=1)
    # Assert
    assert (r["not_simulated"], r["outside_ramp"], "not_computed" in r["checks"][0]) == (3, 0, True)


@pytest.mark.parametrize("least, decided", [(0.9, False), (0.0, True)])
def test_broken_pump_draws_are_named_when_they_could_decide(tmp_path, least, decided):
    # Arrange
    net = _netlist(tmp_path, "charge_pump", "iref upb dn out vdd vss")
    targets = dict(v_lo_v=0.4, v_hi_v=1.4, mismatch_max=0.05, mismatch_yield_min=least)
    # Act
    r = measure_random(Breaks(), tmp_path, net, targets, dict(iref_ua=100), STD, runs=4, jobs=1)
    # Assert
    assert ("not_computed" in r["checks"][0], r["checks"][0]["met"]) == (not decided, decided)


def _sizing_breaks(ctx, d, guard):
    raise SimulationError("the simulation broke off")


def _one_size_lost(ctx, d, guard):
    d.mkdir(parents=True)
    return None, guard, [dict(ok=False), dict(ok=False, why="the simulation broke off")]


@pytest.mark.parametrize("size", [_sizing_breaks, _one_size_lost])
def test_no_size_is_incomplete_when_sizes_were_lost(tmp_path, size):
    # Arrange
    ctx = SimpleNamespace(circuit=SimpleNamespace(size=size), log=lambda *parts: None)
    # Act
    h, _, _ = _run_round(ctx, tmp_path / "round1", {}, 0.03)
    verdict, _ = judge(dict(h, checks={}, targets=[], corners={}))
    # Assert
    assert verdict == "incomplete"
