from types import SimpleNamespace

from scitex_eda._circuits import get_circuit
from scitex_eda._pdk import get_pdk

CIRCUIT, PDK = get_circuit("charge_pump"), get_pdk("sky130A")
CTX = SimpleNamespace(targets=dict(mismatch_max=0.05), judged=[dict(name="slow")])


def _round(before, after, slow=None):
    corners = dict(slow=dict(mismatch_pct=slow)) if slow else {}
    return dict(
        before_layout=dict(mismatch_pct=before),
        after_layout=dict(mismatch_pct=after),
        corners=corners,
        wire_ff={},
    )


def test_mirror_wires_of_the_low_supply_topology_are_wide():
    # Arrange
    params = dict(CIRCUIT.start, cascode="n", nfp=64)
    # Act
    cell = CIRCUIT.topology(params, PDK.l_min)
    # Assert
    assert {"vr", "vo", "yr", "yo"} <= set(cell["netw"])


def test_loss_in_the_layout_is_subtracted_in_the_next_round():
    # Arrange
    h = _round(before=2.57, after=5.06)
    # Act
    guard = CIRCUIT.learn(CTX, {}, h)
    # Assert
    assert abs(guard["wire_loss"] - 0.0249) < 1e-9


def test_missed_corner_tightens_the_limit():
    # Arrange
    h = _round(before=2.0, after=2.0, slow=6.0)
    # Act
    guard = CIRCUIT.learn(CTX, {}, h)
    # Assert
    assert guard["mismatch"] < 0.8
