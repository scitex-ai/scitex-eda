import hashlib
import re

import pytest

from scitex_eda._circuits import get_circuit, list_circuits
from scitex_eda._pdk import get_pdk
from scitex_eda._physical import LAYOUT_FAULTS, widen_first_device

PDK = get_pdk("sky130A")


def _draw(name, fault=None):
    c = get_circuit(name)
    layout, ckt = PDK.layouts[c.layout], c.topology(dict(c.start), PDK.l_min)
    return layout, ckt, layout.generate(ckt, fault)[0]


# The layout must not depend on the Python version: these values hold for every version in CI.
LAYOUT_SHA256 = {
    "charge_pump": "8c4cef56c0af7c76",
    "ring_vco": "588fc5b442b30b98",
    "rx_slicer": "4fcf79da8baab7fb",
    "tx_driver": "49b590ca39717692",
}


@pytest.mark.parametrize("name", list_circuits())
def test_layout_is_the_same_on_every_python(name):
    # Arrange
    text = "\n".join(_draw(name)[2])
    # Act
    found = hashlib.sha256(text.encode()).hexdigest()[:16]
    # Assert
    assert found == LAYOUT_SHA256[name]


@pytest.mark.parametrize("name", list_circuits())
def test_every_coordinate_is_on_the_grid(name):
    # Arrange
    commands = _draw(name)[2]
    # Act
    um = [float(x) for c in commands for x in re.findall(r"(-?[\d.]+)um", c)]
    # Assert
    assert um and all(abs(x / 0.005 - round(x / 0.005)) < 1e-6 for x in um)


@pytest.mark.parametrize("fault", LAYOUT_FAULTS)
@pytest.mark.parametrize("name", list_circuits())
def test_planted_fault_changes_the_layout(name, fault):
    # Arrange
    good = _draw(name)[2]
    # Act
    bad = _draw(name, fault)[2]
    # Assert
    assert bad != good


@pytest.mark.parametrize("name", list_circuits())
def test_netlist_has_the_number_of_devices_lvs_expects(name):
    # Arrange
    layout, ckt, _ = _draw(name)
    # Act
    n = sum(1 for x in layout.netlist(ckt).splitlines() if PDK.fet.match(x))
    # Assert
    assert n == layout.device_count(ckt) > 0


@pytest.mark.parametrize("name", list_circuits())
def test_wrong_width_changes_exactly_one_line(name):
    # Arrange
    layout, ckt, _ = _draw(name)
    good = layout.netlist(ckt).splitlines()
    # Act
    bad = widen_first_device("\n".join(good)).splitlines()
    # Assert
    assert sum(a != b for a, b in zip(good, bad, strict=True)) == 1


def test_ring_with_an_even_number_of_stages_is_refused():
    # Arrange
    c = get_circuit("ring_vco")
    # Act
    # Assert
    with pytest.raises(ValueError, match="odd"):
        c.topology(dict(c.start, stages=4), PDK.l_min)


def test_unknown_corner_is_refused(tmp_path):
    # Arrange
    # Act
    # Assert
    with pytest.raises(ValueError, match="no corner"):
        PDK.model_lines(None, "typical")


@pytest.mark.parametrize("name", ["charge_pump", "rx_slicer", "tx_driver"])
def test_wire_on_a_net_without_a_device_is_left_out(name):
    # Arrange
    layout, ckt, _ = _draw(name)
    real = next(d["g"] for d in ckt["devs"] if d["g"] not in ("vdd", "vss"))
    # Act
    caps = [x for x in layout.netlist(ckt, {"nowhere": 3, real: 3}).splitlines() if x[:2] == "Cw"]
    # Assert
    assert [c.split()[1] for c in caps] == [real]
