"""The plan of every kind of analysis. The numbers of points were measured on ngspice 41 and 42."""

import json
import random
from pathlib import Path

import numpy as np
import pytest

from scitex_eda._tools._analysis import analysis, ask, missing, number, planned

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


def _said(rows, tol=1e-3):
    """What ngspice prints: the rows of its one analysis and, when asked, its tolerance."""
    return f"No. of Data Rows : {rows}\nreltol      (current) = {tol:g}\n"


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
    why = missing(line, axis, _said(len(axis)))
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
    why = missing(line, axis, _said(len(axis)))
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
    why = missing(line, axis, _said(len(axis)))
    # Assert
    assert why is None


# Ends just below, on and just above a step and its tolerance: line, option, rows and last value of ngspice 41 and 42
ENDS = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "recorded" / "sweep_ends.json").read_text()
)


@pytest.mark.parametrize("line, option, rows, last", ENDS)
def test_a_sweep_ends_where_ngspice_ends_it(line, option, rows, last):
    # Arrange
    tol = float(option.partition("=")[2] or 1e-3)
    # Act
    plan = planned(analysis(line), tol)
    # Assert
    assert (len(plan), plan[-1]) == (rows, pytest.approx(last, rel=1e-8, abs=1e-12))


def test_an_end_just_below_a_step_still_includes_it():
    # Arrange
    line, steps = ".ac oct 3 1 7.995", 2.0 ** (np.arange(10) / 3)
    # Act
    found = [missing(line, x, _said(len(x))) for x in (steps, steps[:-1])]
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


NINE, TEN = (2.0 ** (np.arange(n) / 3) for n in (9, 10))


@pytest.mark.parametrize(
    "remark",
    [
        "* .options reltol=0.1",
        ".options gmin=1e-12 ; reltol=0.1",
        ".options reltol=0.1\n.options reltol=1e-3",
    ],
)
def test_the_deck_is_not_asked_for_the_tolerance(remark):
    # Arrange
    deck = f"{remark}\n.ac oct 3 1 7.9"  # with 0.1 it would need ten points
    # Act
    why = [missing(deck, x, _said(len(x))) for x in (NINE, TEN)]
    # Assert
    assert why == [None, "10 of 9 points"]


def test_the_tolerance_that_ngspice_used_decides():
    # Arrange
    deck = ".ac oct 3 1 7.9\n.include options.inc"
    # Act
    why = [missing(deck, x, _said(len(x), 0.03)) for x in (NINE, TEN)]
    # Assert
    assert why == ["9 of 10 points", None]


@pytest.mark.parametrize(
    "said, words",
    [
        ("", "0 finished analyses"),
        (_said(10) + _said(10), "2 finished analyses"),
        (_said(9), "10 rows in the file, ngspice computed 9"),
    ],
)
def test_ngspice_has_to_report_the_rows_of_the_file(said, words):
    # Arrange
    # Act
    why = missing(".ac oct 3 1 8", TEN, said)
    # Assert
    assert words in why


@pytest.mark.parametrize(
    "said", ["No. of Data Rows : 10\n", _said(10) + "reltol (current) = 0.1\n"]
)
def test_an_ac_sweep_without_one_answer_is_refused(said):
    # Arrange
    # Act
    # Assert
    with pytest.raises(ValueError, match="did not say"):
        missing(".ac oct 3 1 8", TEN, said)


def test_an_end_at_the_edge_of_the_tolerance_is_refused():
    # Arrange
    edge = 8 / (1 + 2 ** (1 / 3) * 1e-3)
    # Act
    # Assert
    with pytest.raises(ValueError, match="too close"):
        missing(f".ac oct 3 1 {edge!r}", TEN, _said(10))


@pytest.mark.parametrize(
    "line",
    [
        ".ac oct 3 1 7.9 ; .options reltol=0.1",
        ".ac oct 3 1 7.9 $ remark",
        ".ac oct 3 1 7.9;remark",
        ".ac oct 3 1 7.9$remark",
        ".ac oct 3 1\n+ 7.9",
        ".ac oct 3 1 7.9\n* remark\n\n + 9",
        ".ac oct 3 1 {last}",
        ".dc V1 0 1 0.5;V2 0 1 0.5",
        ".tran 1n 1u ; remark",
        ".op ; remark",
        ".op;remark",
        ".op$remark",
        ".dc;V1 0 1 0.5",
        ".ac",
        ".ac foo 10 1 1000",
        ".ac dec 0 1 1000",
        ".ac dec 1_0 1 1000",
        ".ac dec 10 1a 1000",
        ".ac dec 10 1 1000mil",
        ".ac dec 10 1e-300 1e300",
        ".dc V1 0 1 \u0661",
        ".tran uic 1n 1u",
        ".tran 1n 1u 2u",
        ".tran 0 1u",
    ],
)
def test_an_analysis_that_is_not_one_plain_line_is_refused(line):
    # Arrange
    # Act
    # Assert
    with pytest.raises(ValueError):
        missing(line, NINE, _said(9))


def test_ngspice_is_asked_right_after_the_run():
    # Arrange
    deck = ".ac oct 3 1 8\n.control\n run\noption reltol=0.1\nquit\n.endc"
    # Act
    asked = ask(deck).splitlines()
    # Assert
    assert asked[2:5] == ["run", "option", "option reltol=0.1"]


def test_only_an_ac_deck_is_changed():
    # Arrange
    deck = ".dc V1 0 1 0.1\n.control\nrun\nquit\n.endc"
    # Act
    asked = ask(deck)
    # Assert
    assert asked == deck


@pytest.mark.parametrize(
    "rows, why", [(0, "rows are empty or not numbers"), (1, None), (2, "2 of 1 points")]
)
def test_an_operating_point_is_one_row(rows, why):
    # Arrange
    # Act
    got = missing(".op", np.zeros(rows), _said(rows))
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
        missing(line, np.zeros(9), _said(9))


def test_steps_finer_than_the_digits_are_refused():
    # Arrange
    line = ".dc V1 1 1.00000001 1e-9"
    # Act
    axis = planned(analysis(line))
    why = missing(line, axis, _said(len(axis)))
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
    why = missing(".tran 10p 1n 0 10p", axis, _said(len(axis)))
    # Assert
    assert why is None if words is None else why.startswith(words)


def test_a_time_run_with_two_numbers_only_is_read():
    # Arrange
    # Act
    why = missing(".tran 10p 1n", TIMES, _said(101))
    # Assert
    assert why is None


@pytest.mark.parametrize("line", [".tran 10p 1n 0.5n 10p", ".TRAN 1e-11 1e-9 5e-10 1e-11 UIC"])
def test_a_time_run_may_start_late(line):
    # Arrange
    # Act
    why = missing(line, TIMES[50:], _said(51))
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


WORDS = [
    ".op",
    ".dc",
    ".ac",
    ".tran",
    ".AC",
    ".Dc",
    ".options",
    "op",
    ".",
    "",
    "dec",
    "oct",
    "lin",
    "uic",
    "temp",
]
WORDS += [
    "V1",
    "r.x1",
    "0",
    "1",
    "-1",
    "5",
    "10",
    "1e3",
    "1n",
    "1u",
    "2meg",
    "0.1",
    "-0.1",
    "1.",
    ".5",
    "1e-9",
    "8",
]
WORDS += [
    "1e999",
    "1e-999",
    "nan",
    "inf",
    "1_0",
    "1..2",
    "--1",
    "1e",
    "1mil",
    "1a",
    "{f}",
    "'x'",
    "(",
    "\u0661",
    "\x00",
]
WORDS += ["9" * 5000, "99999999", "9999999", "reltol=0.1", "*", "+"]
GLUE = [
    " ",
    " ",
    " ",
    " ",
    " ",
    " ",
    "  ",
    "\t",
    "",
    ";",
    " ; ",
    "$",
    " $ ",
    "\n",
    "\n+",
    "\r\n",
    "\x0b",
    "\x0c",
    "\u2028",
    ",",
]
GOOD = [
    ".op",
    ".dc V1 0 1 0.1",
    ".ac dec 10 1 1000",
    ".ac oct 3 1 9",
    ".ac lin 5 1 100",
    ".tran 1n 1u 0 1n uic",
]


def _broken_line(k):
    """Words in any order, or a good line with one or two characters changed, added or lost."""
    r = random.Random(k)
    if k % 2:
        return "".join(x for _ in range(r.randint(1, 8)) for x in (r.choice(WORDS), r.choice(GLUE)))
    line = r.choice(GOOD)
    for _ in range(r.randint(1, 2)):
        at = r.randrange(len(line) + 1)
        line = line[:at] + r.choice([*GLUE, *WORDS, "x", "-", "."]) + line[at + r.randint(0, 2) :]
    return line


@pytest.mark.parametrize("first", range(0, 1000, 100))
def test_a_broken_line_gives_a_plan_or_the_refusal(first):
    # Arrange
    other = []
    # Act
    for line in map(_broken_line, range(first, first + 100)):
        for step in (
            lambda x: planned(analysis(x)),
            lambda x: ask(x + "\n.control\nrun\n.endc"),
            lambda x: missing(x, TEN, _said(10)),
            lambda x: missing(x, TEN[:0], _said(0)),
        ):
            try:
                step(line)
            except ValueError:
                pass
            except Exception as e:  # anything but the refusal
                other.append((line[:80], repr(e)))
    # Assert
    assert other == []
