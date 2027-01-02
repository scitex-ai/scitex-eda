"""Receiver sizing: the mismatch run of a size has to be complete before the size is chosen."""

import re
from types import SimpleNamespace

import numpy as np
import pytest

from scitex_eda._circuits import rx_slicer as rx
from scitex_eda._tools._ngspice import SimulationError

UI, VCM = 1e-9, 1.65
TARGETS = dict(
    rate_gbps=1, vin_min_mv=20, delay_max_ps=300, sys_offset_max_mv=5, sigma_offset_max_mv=6
)


class Draws:
    """A simulator whose receiver has one offset per draw. `broken` draws break off, per size."""

    def __init__(self, broken, far=()):
        self.broken, self.far, self.used = broken, far, set()

    def run(self, d, tag, body, corner="tt", temp=27, seed=None, timeout=0):
        self.used.add(d.name)
        if (d.name, seed) in self.broken:
            raise SimulationError("the simulation broke off at 1e-9")
        offset = 1.0 if (d.name, seed) in self.far else 0.001 * (-1) ** seed
        pairs = re.search(r"^Vp inp 0 pwl\(\n(.*?)\)", body, re.M | re.S)[1].replace("+", "")
        x = np.array(pairs.split(), float).reshape(-1, 2)
        t = np.arange(0, x[-1, 0], UI / 20)
        v = np.where(2 * (np.interp(t, *x.T) - VCM) > offset, 1.8, -1.8)
        return np.array([t, v, 0 * v, 0 * v])


def _size(monkey, tmp_path, sim, sizes=2):
    """The real sizing after the grid. The grid itself hands over `sizes` good sizes."""
    said = []
    small = dict(win=8.0, nfin=8, lin=0.3, wcn=8.0, nfcn=8)
    rows = [dict(params=dict(small, n=i), quick=dict(delay_ps=100), ok=True) for i in range(sizes)]
    monkey.setattr(rx, "size_on_grid", lambda *a: (list(rows), rows))
    ctx = SimpleNamespace(
        sim=sim, jobs=1, search=dict(mismatch_runs=6), targets=TARGETS,
        conditions=dict(vcm_v=VCM, load_ff=20, clk_rise_ps=50),
        point=dict(corner="tt", temp_c=27, vdd_v=1.8),
        pdk=SimpleNamespace(avt_mv_um=3.0, l_min=0.15),
        netlist=lambda p, wire: ".subckt rx_slicer inp inn clk q qb vdd vss\n.ends\n",
        log=lambda *parts: said.append(" ".join(map(str, parts))),
    )  # fmt: skip
    params, _, rows = rx.size(ctx, tmp_path / "sizing", {})
    return params, rows, said


def test_a_size_with_all_draws_is_chosen(monkeypatch, tmp_path):
    # Arrange
    # Act
    params, _, _ = _size(monkeypatch, tmp_path, Draws(set()))
    # Assert
    assert params["n"] == 0


def test_a_size_with_one_missing_draw_is_not_chosen(monkeypatch, tmp_path):
    # Arrange
    sim = Draws({("precheck0", 3)})
    # Act
    params, _, _ = _size(monkeypatch, tmp_path, sim)
    # Assert
    assert params["n"] == 1


def test_no_size_is_chosen_when_every_size_misses_a_draw(monkeypatch, tmp_path):
    # Arrange
    sim = Draws({("precheck0", 3), ("precheck1", 1), ("precheck1", 2)})
    # Act
    params, rows, _ = _size(monkeypatch, tmp_path, sim)
    # Assert
    assert (params, [r["why"][:12] for r in rows]) == (None, ["1 of 6 draws", "2 of 6 draws"])


def test_the_log_names_the_number_of_missing_draws(monkeypatch, tmp_path):
    # Arrange
    # Act
    _, _, said = _size(monkeypatch, tmp_path, Draws({("precheck0", 3), ("precheck0", 5)}))
    # Assert
    assert any("2 of 6 draws could not be simulated" in x for x in said)


def test_a_draw_outside_the_ramp_is_not_left_out_of_the_judgement(monkeypatch, tmp_path):
    # Arrange
    sim = Draws(set(), far={("precheck0", 2)})
    # Act
    params, _, _ = _size(monkeypatch, tmp_path, sim, sizes=1)
    # Assert
    assert params is None


@pytest.mark.parametrize("lost, learned", [(True, False), (False, True)])
def test_only_a_computed_miss_raises_the_demand(monkeypatch, lost, learned):
    # Arrange
    c = dict(met=False, not_computed="a draw broke off") if lost else dict(met=False)
    monkeypatch.setattr(rx, "_mismatch", lambda *a: dict(checks=[c], sigma_mv=8.0))
    # Act
    _, guard = rx.verify(None, None, None, dict(sigma_pre=5.0))
    # Assert
    assert ("sigma_ratio" in guard) == learned
