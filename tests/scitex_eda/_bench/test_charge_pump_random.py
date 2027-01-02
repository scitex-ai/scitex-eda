"""Random device mismatch of the pump: share of seeded draws within the mismatch limit."""

import numpy as np
import pytest

from scitex_eda._bench.charge_pump import full_sweep, measure_random
from scitex_eda._circuits import get_circuit
from scitex_eda._tools._ngspice import SimulationError

TARGETS = dict(
    i_ua=100, i_tol=0.1, v_lo_v=0.4, v_hi_v=1.4, mismatch_max=0.05, mismatch_yield_min=0.9
)
POINT = dict(corner="tt", temp_c=27, vdd_v=1.8)


class Fake:
    """Down current is off by `error` of the up current, per seed."""

    def __init__(self, errors, broken=()):
        self.errors, self.broken, self.corners = errors, set(broken), set()

    def run(self, d, tag, body, corner="tt", temp=27, seed=None):
        self.corners.add(corner)
        if seed in self.broken:
            raise RuntimeError("no convergence")
        v = np.linspace(0.4, 1.4, 11)
        up = tag.endswith("up")
        i = np.full_like(v, 100e-6 if up else -100e-6 * (1 + self.errors[seed - 1]))
        return v, i


def _run(tmp_path, errors, broken=()):
    net = tmp_path / "pump.spice"
    net.write_text(".subckt charge_pump upb dn out iref vdd 0\n.ends\n")
    sim = Fake(errors, broken)
    r = measure_random(
        sim, tmp_path, net, TARGETS, dict(iref_ua=100), POINT, runs=len(errors), jobs=2
    )
    return r, sim


def test_share_of_draws_within_the_limit_is_reported(tmp_path):
    # Arrange
    errors = [0.0, 0.01, 0.2, 0.02]
    # Act
    r, _ = _run(tmp_path, errors)
    # Assert
    assert (r["within"], r["runs"], r["checks"][0]["met"]) == (3, 4, False)


def test_draws_use_the_mismatch_models(tmp_path):
    # Arrange
    # Act
    _, sim = _run(tmp_path, [0.0, 0.0])
    # Assert
    assert sim.corners == {"mm_fast"}


def test_a_failed_draw_is_not_counted_as_passing(tmp_path):
    # Arrange
    # Act
    r, _ = _run(tmp_path, [0.0] * 10, broken={3, 4})
    # Assert
    assert (r["within"], r["failed"], r["checks"][0]["met"]) == (8, 2, False)


def test_a_pump_without_the_target_is_not_drawn():
    # Arrange
    ctx = type("C", (), dict(targets=dict(mismatch_max=0.05)))()
    # Act
    values, guard = get_circuit("charge_pump").verify(ctx, None, None, {"a": 1})
    # Assert
    assert (values, guard) == ({"checks": []}, {"a": 1})


class Cut(Fake):
    """The sweep ends at half of the output range."""

    def run(self, *a, **k):
        v, i = super().run(*a, **k)
        return v[:5], i[:5]


class Slow(Fake):
    def run(self, *a, **k):
        raise SimulationError("no end after 1 s")  # what the simulator makes of a time-out


@pytest.mark.parametrize("sim", [Cut, Slow])
def test_a_draw_without_a_full_sweep_is_outside(tmp_path, sim):
    # Arrange
    net = tmp_path / "pump.spice"
    net.write_text(".subckt charge_pump upb dn out iref vdd 0\n.ends\n")
    # Act
    r = measure_random(
        sim([0.0, 0.0]), tmp_path, net, TARGETS, dict(iref_ua=100), POINT, runs=2, jobs=1
    )
    # Assert
    assert (r["within"], r["failed"]) == (0, 2)


def test_a_cut_sweep_is_refused():
    # Arrange
    v = np.linspace(0.1, 0.9, 9)
    # Act
    # Assert
    with pytest.raises(RuntimeError, match="stopped"):
        full_sweep(v, TARGETS)
