"""Data that is empty, cut inside a line or not a number never reaches a bench."""

from types import SimpleNamespace

import numpy as np
import pytest

from scitex_eda._tools._ngspice import SimulationError, Simulator, read_columns, refuse_partial


def test_columns_are_returned(tmp_path):
    # Arrange
    f = tmp_path / "a.dat"
    f.write_text(" 0 1\n 1 2\n")
    # Act
    t, v = read_columns(f)
    # Assert
    assert (t.tolist(), v.tolist()) == ([0, 1], [1, 2])


@pytest.mark.filterwarnings("ignore:loadtxt")
@pytest.mark.parametrize("text", ["", " 0 1\n 1\n", " 0 1\n 1 nan\n", " 0 1\n 1 inf\n"])
def test_unusable_data_is_refused(tmp_path, text):
    # Arrange
    f = tmp_path / "a.dat"
    f.write_text(text)
    # Act
    # Assert
    with pytest.raises(RuntimeError, match="simulation output"):
        read_columns(f)


# ---- a run that did not finish, with a small program in the place of ngspice


def _simulator(folder, script):
    program = folder / "ngspice"
    program.write_text("#!/bin/sh\n" + script)
    program.chmod(0o755)
    pdk = SimpleNamespace(model_lines=lambda tc, corner: "", env=lambda tc: {})
    return Simulator(SimpleNamespace(ngspice=program), pdk)


DATA = "printf ' 0 1\\n 1e-9 1\\n' > a.dat\n"
TRAN = ".tran 1e-12 {} 0 1e-12"


def test_a_complete_run_gives_its_columns(tmp_path):
    # Arrange
    sim = _simulator(tmp_path, DATA)
    # Act
    t, _ = sim.run(tmp_path, "a", TRAN.format("1e-9"))
    # Assert
    assert t[-1] == 1e-9


@pytest.mark.parametrize(
    "script, tstop, words",
    [
        ("exit 0\n", "1e-9", "no simulation output"),
        (DATA + "echo 'run simulation(s) aborted'\n", "1e-9", "broke off"),
        (DATA, "2e-9", "stopped at"),
        (DATA + "exit 1\n", "1e-9", "exit status 1"),
        (DATA + "kill -9 $$\n", "1e-9", "signal 9"),
    ],
)
def test_a_run_that_did_not_finish_is_refused(tmp_path, script, tstop, words):
    # Arrange
    sim = _simulator(tmp_path, script)
    # Act
    # Assert
    with pytest.raises(SimulationError, match=words):
        sim.run(tmp_path, "a", TRAN.format(tstop))


def test_a_run_over_its_time_limit_is_refused(tmp_path):
    # Arrange
    sim = _simulator(tmp_path, "exec sleep 5\n")
    # Act
    # Assert
    with pytest.raises(SimulationError, match="no end after"):
        sim.run(tmp_path, "a", TRAN.format("1e-9"), timeout=0.2)


@pytest.mark.parametrize("last, refused", [(1.4, False), (1.15, False), (0.9, True)])
def test_a_sweep_has_to_reach_its_last_step(last, refused):
    # Arrange
    body, axis = ".dc Vo 0.4 1.4 0.25", np.array([0.4, last])
    # Act
    try:
        got = refuse_partial(body, "", axis, "log")
    except SimulationError:
        got = "refused"
    # Assert
    assert (got == "refused") == refused


@pytest.mark.parametrize(
    "line", [".dc V1 1.8 0 -0.1", ".tran 10p 2n", ".TRAN 1e-11 2e-9", ".tran 10ps 2ns uic"]
)
def test_the_planned_end_is_read_with_units(line):
    # Arrange
    axis = np.array([0, 1e-9]) if "tran" in line.lower() else np.array([1.8, 0.9])
    # Act
    # Assert
    with pytest.raises(SimulationError, match="stopped"):
        refuse_partial(line, "", axis, "log")
