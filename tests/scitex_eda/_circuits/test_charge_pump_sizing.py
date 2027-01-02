"""The real pump sizing with a small program in the place of ngspice: a sweep without its last point chooses nothing."""

from types import SimpleNamespace

import pytest

from scitex_eda._circuits import Context, get_circuit
from scitex_eda._circuits.charge_pump import size
from scitex_eda._pdk import get_pdk
from scitex_eda._tools._ngspice import Simulator

TARGETS = dict(i_ua=100, i_tol=0.1, v_lo_v=0.4, v_hi_v=1.4, mismatch_max=0.05)


def _size(folder, voltages):
    """Both currents are exactly right at every voltage that the program writes."""
    program = folder / "ngspice"
    program.write_text(
        f'#!/bin/sh\nf="${{2%.spice}}.dat"\nfor v in {voltages}; do echo " $v 1e-4"; done > "$f"\n'
        'echo "No. of Data Rows : $(wc -l < "$f")"\n'
    )
    program.chmod(0o755)
    plain = SimpleNamespace(model_lines=lambda tc, corner: "", env=lambda tc: {})
    circuit, said = get_circuit("charge_pump"), []
    ctx = Context(
        circuit=circuit, pdk=get_pdk("sky130A"),
        sim=Simulator(SimpleNamespace(ngspice=program), plain), targets=TARGETS,
        conditions=dict(iref_ua=100), start=dict(circuit.start),
        point=dict(corner="tt", temp_c=27, vdd_v=1.8), corners=[], search={},
        jobs=4, log=lambda *parts: said.append(" ".join(map(str, parts))),
    )  # fmt: skip
    params, _, _ = size(ctx, folder / "sizing", {})
    return params, said


def test_complete_sweeps_choose_a_size(tmp_path):
    # Arrange
    # Act
    params, _ = _size(tmp_path, "0.4 0.65 0.9 1.15 1.4")
    # Assert
    assert params is not None


SPOILED = {
    "0.4 0.65 0.9 1.15": "4 of 5 points",
    "0.65 0.9 1.15 1.4": "4 of 5 points",
    "0.4 0.65 0.9 1.15 1.15": "point 5 is at 1.15, not at 1.4",
}


@pytest.mark.parametrize("voltages", SPOILED)
def test_sweeps_without_an_end_choose_no_size(tmp_path, voltages):
    # Arrange
    # Act
    params, _ = _size(tmp_path, voltages)
    # Assert
    assert params is None


@pytest.mark.parametrize("voltages, words", SPOILED.items())
def test_the_log_says_what_is_missing(tmp_path, voltages, words):
    # Arrange
    # Act
    _, said = _size(tmp_path, voltages)
    # Assert
    assert any(words in x for x in said)
