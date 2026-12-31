import numpy as np
import pytest

from scitex_eda._bench.charge_pump import arrival, settle_steps, startup_deck

T = np.linspace(0, 10e-6, 1001)


def test_arrival_is_counted_from_the_end_of_the_ramps():
    # Arrange
    i = np.where(T < 4e-6, 0.0, 200e-6)
    # Act
    got = arrival(T, i, 200e-6, t0=1e-6)
    # Assert
    assert got == pytest.approx(3e-6, abs=2e-8)


def test_pump_that_stays_off_never_arrives():
    # Arrange
    i = np.full_like(T, 1e-8)
    # Act
    got = arrival(T, i, 200e-6, t0=1e-6)
    # Assert
    assert got is None


def test_current_that_drops_again_has_not_arrived():
    # Arrange
    i = np.where((T > 2e-6) & (T < 8e-6), 200e-6, 0.0)
    # Act
    got = arrival(T, i, 200e-6, t0=1e-6)
    # Assert
    assert got is None


def test_sink_current_is_compared_with_its_sign():
    # Arrange
    i = np.full_like(T, 200e-6)
    # Act
    got = arrival(T, i, -200e-6, t0=1e-6)
    # Assert
    assert got is None


def test_current_that_is_there_at_once_needs_no_time():
    # Arrange
    i = np.full_like(T, 200e-6)
    # Act
    got = arrival(T, i, 200e-6, t0=1e-6)
    # Assert
    assert got == 0.0


def test_reference_source_is_limited_by_the_supply():
    # Arrange
    ramp = 1e-6
    # Act
    deck = startup_deck(1.8, 100, True, ramp, False, 1e-5)
    # Assert
    assert "max(v(vdd)-v(iref),0)" in deck


def test_steps_that_alternate_around_the_current_do_not_hide_it():
    # Arrange
    i = 200e-6 * (1 + 0.3 * (-1.0) ** np.arange(len(T)))
    # Act
    got = arrival(*settle_steps(T, i), 200e-6, t0=1e-6)
    # Assert
    assert got == 0.0
