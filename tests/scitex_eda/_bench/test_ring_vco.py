import numpy as np
import pytest

from scitex_eda._bench.ring_vco import measure_frequency, oscillate, reachable


def _square(f, vdd=1.8, amplitude=1.0, tstop=60e-9, n=4000):
    t = np.linspace(0, tstop, n)
    return t, vdd / 2 * (1 + amplitude * np.tanh(8 * np.sin(2 * np.pi * f * t))), -1e-4 * np.ones(n)


def test_frequency_of_a_known_wave():
    # Arrange
    t, v, i = _square(250e6)
    # Act
    o = measure_frequency(t, v, i, 1.8, 18e-9)
    # Assert
    assert o["f"] == pytest.approx(250e6, rel=1e-3)


def test_reduced_swing_is_not_an_oscillation():
    # Arrange
    t, v, i = _square(250e6, amplitude=0.6)
    # Act
    o = measure_frequency(t, v, i, 1.8, 18e-9)
    # Assert
    assert o is None


def test_flat_output_is_not_an_oscillation():
    # Arrange
    t = np.linspace(0, 60e-9, 4000)
    # Act
    o = measure_frequency(t, np.full(4000, 0.9), np.zeros(4000), 1.8, 18e-9)
    # Assert
    assert o is None


def test_tuning_range_stops_at_the_supply_of_the_corner():
    # Arrange
    vctl = [0.6, 0.9, 1.5, 1.8]
    # Act
    got = reachable(vctl, 1.62)
    # Assert
    assert got == [0.6, 0.9, 1.5]


class _SlowStart:
    """A simulator whose circuit settles at f after some slower cycles, as real rings do."""

    def __init__(self, f):
        self.f = f

    def run(self, d, tag, body, corner, temp):
        line = next(x for x in body.splitlines() if x.startswith(".tran")).split()
        step, stop = float(line[1]), float(line[2])
        t = np.arange(0, stop + step / 2, step)
        phase = self.f * (t - 2e-9 * (1 - np.exp(-t / 3e-9)))
        v = 0.9 * (1 + np.tanh(8 * np.sin(2 * np.pi * phase)))
        return t, v, -1e-4 * np.ones(len(t))


@pytest.mark.parametrize("f", [60e6, 400e6, 1.2e9, 1.6e9, 3e9])
def test_an_oscillation_is_measured_whether_slow_or_fast(tmp_path, f):
    # Arrange
    net = tmp_path / "x.spice"
    net.write_text(".subckt ring_vco vctl out vdd 0\n.ends\n")
    point = dict(vdd_v=1.8, corner="tt", temp_c=27)
    # Act
    o = oscillate(_SlowStart(f), tmp_path, "x", net, 0.9, 5, point)
    # Assert
    assert o and o["f"] == pytest.approx(f, rel=2e-3)
