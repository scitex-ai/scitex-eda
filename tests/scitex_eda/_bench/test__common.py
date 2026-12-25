import ast
from pathlib import Path

import numpy as np
import pytest

import scitex_eda._bench as bench
from scitex_eda._bench._common import band, bits_to_pts, check, crossings, eye, prbs7


def _wave(bits, ui, swing=0.3, rise=5e-11, n=400):
    pts = bits_to_pts([swing if b else -swing for b in bits], ui, rise)
    t = np.linspace(0, len(bits) * ui, len(bits) * n)
    return t, np.interp(t, *zip(*pts))


def test_prbs7_repeats_after_127_bits_with_64_ones():
    # Arrange
    # Act
    b = prbs7(254)
    # Assert
    assert b[:127] == b[127:] and sum(b[:127]) == 64


def test_crossings_are_interpolated():
    # Arrange
    t = np.array([0.0, 1.0, 2.0])
    # Act
    c = crossings(t, np.array([-1.0, 3.0, -1.0]))
    # Assert
    assert c == pytest.approx([0.25, 1.75])


def test_eye_of_a_clean_wave_has_no_errors_and_full_height():
    # Arrange
    bits, ui = prbs7(131), 1e-9
    # Act
    e = eye(*_wave(bits, ui), bits, ui)
    # Assert
    assert (e["bit_errors"], round(e["eye_height_mv"])) == (0, 600)


def test_eye_counts_one_inverted_bit():
    # Arrange
    bits, ui = prbs7(131), 1e-9
    sent = list(bits)
    sent[60] ^= 1
    # Act
    e = eye(*_wave(bits, ui), sent, ui)
    # Assert
    assert e["bit_errors"] == 1


def test_eye_without_transitions_is_not_ok():
    # Arrange
    t = np.linspace(0, 1e-7, 1000)
    # Act
    e = eye(t, np.ones(1000), prbs7(100), 1e-9)
    # Assert
    assert e["ok"] is False


@pytest.mark.parametrize("op, limit", [("<=", 5), (">=", 5), ("within", [0, 5])])
def test_unmeasured_value_never_meets_a_limit(op, limit):
    # Arrange
    # Act
    c = check("x", None, op, limit)
    # Assert
    assert c["met"] is False


@pytest.mark.parametrize(
    "value, met", [(242.5, True), (257.5, True), (242.4, False), (257.6, False)]
)
def test_band_limits_are_inclusive(value, met):
    # Arrange
    # Act
    c = check("f", value, "within", band(250, 0.03))
    # Assert
    assert c["met"] is met


# ---- the judge shares no code with the design

FILES = sorted(Path(bench.__file__).parent.glob("*.py"))
FORBIDDEN = ("_circuits", "_pdk", "_flow", "_physical")


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_bench_never_imports_design_code(path):
    # Arrange
    nodes = [
        n
        for n in ast.walk(ast.parse(path.read_text()))
        if isinstance(n, (ast.Import, ast.ImportFrom))
    ]
    # Act
    names = [f"{getattr(n, 'module', '')} {' '.join(a.name for a in n.names)}" for n in nodes]
    # Assert
    assert not [n for n in names if any(f in n for f in FORBIDDEN)]
