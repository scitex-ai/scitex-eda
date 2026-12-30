"""The FET pattern must count every 1.8 V flavour, not only the plain devices."""

import pytest

from scitex_eda._pdk import get_pdk
from scitex_eda._tools._magic import count_fets

FET = get_pdk("sky130A").fet


@pytest.mark.parametrize(
    "model", ["nfet_01v8", "pfet_01v8", "pfet_01v8_hvt", "nfet_01v8_lvt", "pfet_01v8_lvt"]
)
def test_every_1v8_flavour_is_counted(model):
    # Arrange
    netlist = f"X0 d g s b sky130_fd_pr__{model} w=0.42 l=0.15"
    # Act
    n = count_fets(netlist, FET)
    # Assert
    assert n == 1


def test_other_subcircuits_are_not_counted():
    # Arrange
    netlist = "Xdut a b c sky130_fd_sc_hd__inv_1\nX1 a b sky130_fd_pr__res_high_po"
    # Act
    n = count_fets(netlist, FET)
    # Assert
    assert n == 0
