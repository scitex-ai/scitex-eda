import pytest

from scitex_eda._tools._netgen import read_lvs


def test_matching_circuits_are_a_match(final_round):
    # Arrange
    # Act
    r = read_lvs(final_round / "lvs.rpt")
    # Assert
    assert (r["match"], r["flags"]) == (True, [])


@pytest.mark.parametrize("fault", ["open", "short", "wrong_width_netlist"])
def test_planted_fault_is_not_a_match(vco_run, fault):
    # Arrange
    # Act
    r = read_lvs(vco_run / "faults" / fault / "lvs.rpt")
    # Assert
    assert (r["match"], r["final"] != "none") == (False, True)


def test_missing_report_is_not_a_match(tmp_path):
    # Arrange
    # Act
    r = read_lvs(tmp_path / "none.rpt")
    # Assert
    assert (r["match"], r["final"]) == (False, "none")
