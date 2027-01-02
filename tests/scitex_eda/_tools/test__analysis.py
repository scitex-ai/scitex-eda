"""The plan of every kind of analysis. The numbers of points were measured on ngspice 41 and 42."""

import numpy as np
import pytest

from scitex_eda._tools._analysis import analysis, missing, number, points

MEASURED = {
    ".op": 1,
    ".dc V1 0.4 1.4 0.25": 5,
    ".dc V1 0 1 0.3": 4,
    ".dc V1 0 1 0.1": 11,
    ".dc V1 0.1 1.7 0.05": 33,
    ".dc V1 1.8 0 -0.1": 19,
    ".dc V1 0.4 1.4 0.049999999999999996": 21,
    ".dc V1 0.3 1.3 0.0999999": 11,
    ".dc V1 0 1 0.3333333333": 4,
    ".dc V1 1 1 0.1": 1,
    ".dc V1 0 1 0.5 V2 0 1 0.25": 15,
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
    n = points(words)
    # Assert
    assert n == rows


@pytest.mark.parametrize("line, rows", MEASURED.items())
@pytest.mark.parametrize("off", [-1, 1])
def test_one_point_less_or_more_is_not_complete(line, rows, off):
    # Arrange
    axis = np.zeros(rows + off)
    # Act
    why = missing(line, axis)
    # Assert
    assert why == f"{rows + off} of {rows} points"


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
        (np.append(TIMES[:60], TIMES[40:]), "times are missing"),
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


@pytest.mark.parametrize("deck", ["R1 a 0 1", ".op\n.dc V1 0 1 0.1", ".control\ntran 1n 1u\n.endc"])
def test_a_deck_without_one_clear_plan_is_refused(deck):
    # Arrange
    # Act
    # Assert
    with pytest.raises(ValueError, match="needs one"):
        missing(deck, TIMES)


@pytest.mark.parametrize(
    "text, value", [("1e-9", 1e-9), ("10n", 1e-8), ("10ns", 1e-8), ("2meg", 2e6), ("-0.1", -0.1)]
)
def test_numbers_are_read_with_units(text, value):
    # Arrange
    # Act
    got = number(text)
    # Assert
    assert got == pytest.approx(value)
