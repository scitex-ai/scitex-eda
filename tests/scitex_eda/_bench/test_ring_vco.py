import numpy as np
import pytest

from scitex_eda._bench.ring_vco import measure_frequency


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
