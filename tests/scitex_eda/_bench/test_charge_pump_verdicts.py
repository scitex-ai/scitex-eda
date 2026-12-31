"""The whole charge pump bench with a simulator that returns known currents: what is judged, and what is refused."""

import re

import numpy as np
import pytest

from scitex_eda._bench.charge_pump import arrival, bench, measure_random, sweep_ends, sweep_step

TARGETS = dict(i_ua=100, i_tol=0.1, v_lo_v=0.4, v_hi_v=1.4, mismatch_max=0.05)
COND = dict(iref_ua=100, pulse_ns=1, period_ns=10)
POINT = dict(corner="tt", temp_c=27, vdd_v=1.8)
I = 100e-6


class Pump:
    """Answers each deck the way ngspice would. left(vo) = part of one pulse's charge that stays."""

    def __init__(self, left=lambda vo: 0.0, cut=1.0, cut_start=1.0, down=lambda v: 1.0):
        self.left, self.cut, self.cut_start, self.down, self.tags = left, cut, cut_start, down, []

    def run(self, d, tag, body, corner="tt", temp=27, seed=None):
        self.tags.append(tag)
        dc = re.search(r"\.dc Vo (\S+) (\S+) (\S+)", body)
        if dc:
            lo, hi, step = map(float, dc.groups())
            v = lo + step * np.arange(int((hi - lo) / step + 1e-9) + 1)
            kind = tag.rsplit("_", 1)[-1]
            if kind.endswith("off"):
                return v, np.zeros_like(v)
            return v, np.full_like(v, I) if kind.endswith("up") else -I * self.down(
                v
            ) * np.ones_like(v)
        stop = float(re.search(r"\.tran \S+ (\S+)", body)[1])
        if "_q" in tag:
            t = np.linspace(0, stop, 3001)
            vo = float(re.search(r"Vo out 0 (\S+)", body)[1])
            size = self.left(vo) if tag.endswith("both") else 1.0 if tag.endswith("up") else -1.0
            on = (t % 10e-9 > 2e-9) & (t % 10e-9 <= 3e-9)
            keep = t <= stop * self.cut
            return t[keep], (I * size * on)[keep]
        t = np.linspace(0, stop, 2001)
        keep = t <= stop * self.cut_start
        return t[keep], np.full(keep.sum(), I if tag.endswith("u") else -I)


def _bench(tmp_path, sim, **targets):
    net = tmp_path / "pump.spice"
    net.write_text(".subckt charge_pump upb dn out iref vdd\n.ends\n")
    return bench(sim, tmp_path, "x", net, dict(TARGETS, **targets), COND, POINT)


def _met(r, name):
    return {c["name"]: c["met"] for c in r["checks"]}[name]


def test_a_balanced_pump_passes_the_pulse_check(tmp_path):
    # Arrange
    # Act
    r = _bench(tmp_path, Pump(), pulse_charge_max=0.1)
    # Assert
    assert _met(r, "pulse charge")


def test_charge_left_at_one_end_of_the_range_fails(tmp_path):
    # Arrange
    sim = Pump(left=lambda vo: 0.5 if vo > 1.3 else 0.0)
    # Act
    r = _bench(tmp_path, sim, pulse_charge_max=0.1)
    # Assert
    assert not _met(r, "pulse charge")


@pytest.mark.parametrize("cut", [0.5, 0.8, 0.99])
def test_a_pulse_run_that_stopped_early_is_refused(tmp_path, cut):
    # Arrange
    sim = Pump(left=lambda vo: 9.99, cut=cut)
    # Act
    # Assert
    with pytest.raises(RuntimeError, match="stopped"):
        _bench(tmp_path, sim, pulse_charge_max=0.1)


def test_charge_that_is_not_a_number_is_not_met(tmp_path):
    # Arrange
    sim = Pump(left=lambda vo: np.nan if vo < 0.5 else 0.0)
    # Act
    r = _bench(tmp_path, sim, pulse_charge_max=0.1)
    # Assert
    assert not _met(r, "pulse charge")


def test_start_up_is_tried_in_six_ways_for_both_currents(tmp_path):
    # Arrange
    # Act
    r = _bench(tmp_path, Pump(), startup_us=5)
    # Assert
    assert len({(x["ramp_us"], x["reference"], x["current"]) for x in r["startup"]}) == 12


def test_a_start_up_run_that_stopped_early_is_refused(tmp_path):
    # Arrange
    sim = Pump(cut_start=0.995)
    # Act
    # Assert
    with pytest.raises(RuntimeError, match="stopped"):
        _bench(tmp_path, sim, startup_us=0.1)


def test_a_current_that_is_not_a_number_never_arrives():
    # Arrange
    t = np.linspace(0, 1e-6, 11)
    # Act
    got = arrival(t, np.full_like(t, np.nan), I, 0)
    # Assert
    assert got is None


def test_checks_without_a_target_are_named(tmp_path):
    # Arrange
    # Act
    r = _bench(tmp_path, Pump(), startup_us=5)
    # Assert
    assert [x.split(" (")[0] for x in r["not_checked"]] == [
        "balance of short pulses",
        "random device mismatch",
    ]


def test_the_exact_end_of_the_range_is_judged(tmp_path):
    # Arrange: the down current is wrong only above 1.40 V, between two sweep steps
    sim = Pump(down=lambda v: np.where(v > 1.41, 0.7, 1.0))
    # Act
    r = _bench(tmp_path, sim, v_hi_v=1.42)
    # Assert
    assert not _met(r, "mismatch")


@pytest.mark.parametrize("hi", [1.4, 1.42, 1.37])
def test_random_draws_reach_the_end_of_any_range(tmp_path, hi):
    # Arrange
    net = tmp_path / "pump.spice"
    net.write_text(".subckt charge_pump upb dn out iref vdd\n.ends\n")
    targets = dict(TARGETS, v_hi_v=hi, mismatch_yield_min=0.9)
    # Act
    r = measure_random(Pump(), tmp_path, net, targets, COND, POINT, runs=3, jobs=1)
    # Assert
    assert (r["within"], r["failed"]) == (3, 0)


def test_sweep_step_is_never_larger_than_asked():
    # Arrange
    # Act
    steps = [sweep_step(0.4, hi) for hi in (1.4, 1.42, 0.41)]
    # Assert
    assert steps == pytest.approx([0.05, 1.02 / 21, 0.01])


@pytest.mark.parametrize("vdd, lo, hi", [(1.62, 0.4, 1.52), (1.8, 0.05, 1.75), (1.62, 0.0, 1.62)])
def test_a_good_pump_passes_up_to_the_ends_of_a_wide_range(tmp_path, vdd, lo, hi):
    # Arrange
    net = tmp_path / "pump.spice"
    net.write_text(".subckt charge_pump upb dn out iref vdd\n.ends\n")
    targets, point = dict(TARGETS, v_lo_v=lo, v_hi_v=hi), dict(POINT, vdd_v=vdd)
    # Act
    r = bench(Pump(), tmp_path, "x", net, targets, COND, point)
    # Assert
    assert all(c["met"] for c in r["checks"])


def test_the_shown_curve_keeps_its_steps_at_the_usual_range():
    # Arrange
    # Act
    ends = sweep_ends(TARGETS, 1.8)
    # Assert
    assert ends == (0.1, 1.7)


def test_random_draws_with_a_current_the_wrong_way_are_outside(tmp_path):
    # Arrange
    net = tmp_path / "pump.spice"
    net.write_text(".subckt charge_pump upb dn out iref vdd\n.ends\n")
    targets, sim = dict(TARGETS, mismatch_yield_min=0.9), Pump(down=lambda v: -1.0)
    # Act
    r = measure_random(sim, tmp_path, net, targets, COND, POINT, runs=3, jobs=1)
    # Assert
    assert (r["within"], r["failed"]) == (0, 3)
