"""The plan of every kind of analysis. The numbers of points were measured on ngspice 41 and 42."""

import json
from pathlib import Path

import numpy as np
import pytest

from scitex_eda._tools._analysis import analysis, missing, number, planned, reltol

MEASURED = {
    ".dc V1 0.4 1.4 0.25": 5,
    ".dc V1 0 1 0.3": 4,
    ".dc V1 0 1 0.1": 11,
    ".dc V1 0.1 1.7 0.05": 33,
    ".dc V1 1.8 0 -0.1": 19,
    ".dc V1 0.4 1.4 0.049999999999999996": 21,
    ".dc V1 0.3 1.3 0.0999999": 11,
    ".dc V1 0 1 0.3333333333": 4,
    ".dc V1 1 1 0.1": 1,
    ".ac dec 10 1 1000": 31,
    ".ac dec 10 1 2000": 34,
    ".ac dec 7 3 5000": 23,
    ".ac dec 10 1meg 1g": 31,
    ".ac oct 3 1 8": 10,
    ".ac oct 3 1 9": 10,
    ".ac oct 5 2 1000": 45,
    ".ac lin 11 1 100": 11,
    ".ac lin 1 5 5": 1,
}


@pytest.mark.parametrize("line, rows", MEASURED.items())
def test_the_planned_number_is_what_ngspice_writes(line, rows):
    # Arrange
    words = analysis(f"R1 a 0 1k\n{line}\n.end")
    # Act
    n = len(planned(words))
    # Assert
    assert n == rows


@pytest.mark.parametrize("line", MEASURED)
def test_the_planned_values_are_complete(line):
    # Arrange
    axis = np.array([float(f"{x:.8e}") for x in planned(analysis(line))])
    # Act
    why = missing(line, axis)
    # Assert
    assert why is None


def _shorter(x):
    return x[:-1]


def _longer(x):
    return np.append(x, x[-1])


def _last_missing_and_one_twice(x):
    return np.append(x[:-1], x[-2])


def _first_missing_and_one_twice(x):
    return np.insert(x[1:], 0, x[1])


def _two_exchanged(x):
    return np.concatenate([x[1::-1], x[2:]])


@pytest.mark.parametrize("line", [k for k, n in MEASURED.items() if n > 1])
@pytest.mark.parametrize(
    "spoil",
    [_shorter, _longer, _last_missing_and_one_twice, _first_missing_and_one_twice, _two_exchanged],
)
def test_a_spoiled_sweep_is_not_complete(line, spoil):
    # Arrange
    axis = spoil(planned(analysis(line)))
    # Act
    why = missing(line, axis)
    # Assert
    assert why is not None


WRITTEN = {  # what ngspice 41 and 42 wrote
    ".ac dec 3 1 2000": "1 2.32691817 5.41454816 12.5992105 29.3173318 68.2190321 158.740105 "
    "369.375235 859.505945 2000",
    ".ac dec 7 3 50": "3 4.26434515 6.06154651 8.61617549 12.2474487 17.4091162 24.74616 "
    "35.1753891 50",
    ".ac oct 3 1 9": "1 1.25992105 1.58740105 2 2.5198421 3.1748021 4 5.0396842 6.34960421 8",
    ".ac lin 5 1 100": "1 25.75 50.5 75.25 100",
}


@pytest.mark.parametrize("line, values", WRITTEN.items())
def test_written_frequencies_are_the_planned_ones(line, values):
    # Arrange
    axis = np.array(values.split(), float)
    # Act
    why = missing(line, axis)
    # Assert
    assert why is None


# Ends just below, on and just above a step and its tolerance: line, option, rows and last value of ngspice 41 and 42
ENDS = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "recorded" / "sweep_ends.json").read_text()
)


@pytest.mark.parametrize("line, option, rows, last", ENDS)
def test_a_sweep_ends_where_ngspice_ends_it(line, option, rows, last):
    # Arrange
    words = analysis(line)
    # Act
    plan = planned(words, reltol(option))
    # Assert
    assert (len(plan), plan[-1]) == (rows, pytest.approx(last, rel=1e-8, abs=1e-12))


def test_an_end_just_below_a_step_still_includes_it():
    # Arrange
    line, steps = ".ac oct 3 1 7.995", 2.0 ** (np.arange(10) / 3)
    # Act
    found = [missing(line, steps), missing(line, steps[:-1])]
    # Assert
    assert found == [None, "9 of 10 points"]


@pytest.mark.parametrize(
    "line", [".ac lin 2 1 7", ".ac dec 1 1 5", ".ac dec 10 5 5", ".ac oct 3 0 9", ".dc V1 0 1 0"]
)
def test_a_sweep_that_ngspice_cannot_give_is_refused(line):
    # Arrange
    # Act
    # Assert
    with pytest.raises(ValueError):
        planned(analysis(line))


@pytest.mark.parametrize("rows, why", [(0, "0 of 1 points"), (1, None), (2, "2 of 1 points")])
def test_an_operating_point_is_one_row(rows, why):
    # Arrange
    # Act
    got = missing(".op", np.zeros(rows))
    # Assert
    assert got == why


@pytest.mark.parametrize(
    "line, words",
    [
        (".dc V1 0 1 0.5 V2 0 1 0.5", "two sweeps"),
        ("R1 a 0 1", "needs one"),
        (".op\n.dc V1 0 1 0.1", "needs one"),
        (".control\ntran 1n 1u\n.endc", "needs one"),
    ],
)
def test_a_deck_that_cannot_be_checked_is_refused(line, words):
    # Arrange
    # Act
    # Assert
    with pytest.raises(ValueError, match=words):
        missing(line, np.zeros(9))


def test_steps_finer_than_the_digits_are_refused():
    # Arrange
    line = ".dc V1 1 1.00000001 1e-9"
    # Act
    why = missing(line, planned(analysis(line)))
    # Assert
    assert "nine digits" in why


TIMES = np.linspace(0, 1e-9, 101)


@pytest.mark.parametrize(
    "axis, words",
    [
        (TIMES, None),
        (TIMES[:-1], "it stopped"),
        (TIMES[:50], "it stopped"),
        (TIMES[2:], "it starts"),
        (np.delete(TIMES, 50), "times are missing"),
        (TIMES[::-1], "it stopped"),
        (np.append(TIMES[:60], TIMES[40:]), "the times go back"),
        (np.insert(TIMES, 50, TIMES[50]), None),
        (np.insert(np.delete(TIMES, 50), 49, TIMES[49]), "times are missing"),
    ],
)
def test_a_time_run_needs_both_ends_and_no_gap(axis, words):
    # Arrange
    # Act
    why = missing(".tran 10p 1n 0 10p", axis)
    # Assert
    assert why is None if words is None else why.startswith(words)


@pytest.mark.parametrize("line", [".tran 10p 1n 0.5n 10p", ".TRAN 1e-11\n+ 1e-9 5e-10 1e-11 UIC"])
def test_a_time_run_may_start_late(line):
    # Arrange
    # Act
    why = missing(line, TIMES[50:])
    # Assert
    assert why is None


@pytest.mark.parametrize(
    "text, value", [("1e-9", 1e-9), ("10n", 1e-8), ("10ns", 1e-8), ("2meg", 2e6), ("-0.1", -0.1)]
)
def test_numbers_are_read_with_units(text, value):
    # Arrange
    # Act
    got = number(text)
    # Assert
    assert got == pytest.approx(value)
