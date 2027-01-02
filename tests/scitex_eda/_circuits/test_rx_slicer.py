"""Receiver sizing: the mismatch run of a size has to be complete before the size is chosen.

The sizing is the real one. Only the simulator is another program: a clocked comparator with one offset per draw.
"""

import re

import numpy as np
import pytest

from scitex_eda._circuits import Context, get_circuit
from scitex_eda._circuits.rx_slicer import PRECHECKS, size, verify
from scitex_eda._pdk import get_pdk
from scitex_eda._tools._ngspice import SimulationError

UI, VCM = 1e-9, 1.65
TARGETS = dict(
    rate_gbps=1, vin_min_mv=20, delay_max_ps=300, sys_offset_max_mv=5, sigma_offset_max_mv=6
)


class Comparator:
    """Decides at each clock edge, 100 ps late. Draws named in `broken` break off, those in `far` miss the ramp."""

    def __init__(self, broken=(), far=(), offset_mv=1):
        self.broken, self.far, self.offset = set(broken), set(far), offset_mv * 1e-3

    def run(self, d, tag, body, corner="tt", temp=27, seed=None, timeout=0):
        if (d.name, seed) in self.broken:
            raise SimulationError("the simulation broke off at 1e-9")
        offset = self.offset * (-1) ** seed if seed else 0
        offset = 1.0 if (d.name, seed) in self.far else offset
        pairs = re.search(r"^Vp inp 0 pwl\(\n(.*?)\)", body, re.M | re.S)[1].replace("+", " ")
        x = np.array(pairs.split(), float).reshape(-1, 2).T
        t = np.arange(0, float(re.search(r"^\.tran \S+ (\S+)", body, re.M)[1]), UI / 40)
        edge = (np.floor((t - 1e-10) / UI - 0.5) + 0.5) * UI
        v = np.where(2 * (np.interp(edge, *x) - VCM) > offset, 1.8, 0)
        columns = [t, v, 1.8 - v, 0 * v]
        return np.array(columns if re.search(r"^wrdata .*clk", body, re.M) else columns[:3])


def _context(sim):
    circuit, said = get_circuit("rx_slicer"), []
    ctx = Context(
        circuit=circuit, pdk=get_pdk("sky130A"), sim=sim, targets=TARGETS,
        conditions=dict(vcm_v=VCM, load_ff=20, clk_rise_ps=50), start=dict(circuit.start),
        point=dict(corner="tt", temp_c=27, vdd_v=1.8), corners=[], search=dict(mismatch_runs=6),
        jobs=1, log=lambda *parts: said.append(" ".join(map(str, parts))),
    )  # fmt: skip
    return ctx, said


def _size(folder, sim):
    ctx, said = _context(sim)
    params, _, rows = size(ctx, folder / "sizing", {})
    return params, rows, said


@pytest.fixture
def smallest(tmp_path):
    """The size that is chosen when every draw is computed."""
    return _size(tmp_path / "complete", Comparator())[0]


def test_a_size_with_all_draws_is_chosen(smallest):
    # Arrange
    # Act
    # Assert
    assert smallest is not None


def test_a_size_with_one_missing_draw_is_not_chosen(tmp_path, smallest):
    # Arrange
    sim = Comparator(broken={("precheck0", 3)})
    # Act
    params, _, _ = _size(tmp_path, sim)
    # Assert
    assert params is not None and params != smallest


def test_no_size_is_chosen_when_every_size_misses_a_draw(tmp_path):
    # Arrange
    sim = Comparator(broken={(f"precheck{k}", 3) for k in range(PRECHECKS)})
    # Act
    params, rows, _ = _size(tmp_path, sim)
    # Assert
    assert (params, sum("1 of 6 draws" in r.get("why", "") for r in rows)) == (None, PRECHECKS)


def test_the_log_names_the_number_of_missing_draws(tmp_path):
    # Arrange
    sim = Comparator(broken={("precheck0", 3), ("precheck0", 5)})
    # Act
    _, _, said = _size(tmp_path, sim)
    # Assert
    assert any("2 of 6 draws could not be simulated" in x for x in said)


def test_a_size_with_a_draw_outside_the_ramp_is_not_chosen(tmp_path, smallest):
    # Arrange
    sim = Comparator(far={("precheck0", 2)})
    # Act
    params, _, _ = _size(tmp_path, sim)
    # Assert
    assert params != smallest


@pytest.mark.parametrize("broken, learned", [({("v", 2)}, False), ((), True)])
def test_only_a_computed_miss_raises_the_demand(tmp_path, broken, learned):
    # Arrange
    ctx, _ = _context(Comparator(broken, offset_mv=9))
    net = tmp_path / "n.spice"
    net.write_text(".subckt rx_slicer inp inn clk q qb vdd vss\n.ends\n")
    # Act
    _, guard = verify(ctx, tmp_path / "v", net, dict(sigma_pre=5.0))
    # Assert
    assert ("sigma_ratio" in guard) == learned
