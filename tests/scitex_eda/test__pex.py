"""Both cases are real extractions of real layouts."""

from scitex_eda import compare_extractions


def test_old_magic_is_caught_by_the_cross_check(recorded):
    # Arrange
    d = recorded / "old_magic"
    # Act
    r = compare_extractions(d / "vco_with_r.spice", d / "vco_without_r.spice")
    # Assert
    assert (r["ok"], r["diff_pct"] > 30) == (False, True)


def test_current_magic_agrees_with_itself(final_round):
    # Arrange
    files = final_round / "ring_vco_pex.spice", final_round / "ring_vco_conly.spice"
    # Act
    r = compare_extractions(*files)
    # Assert
    assert (r["ok"], abs(r["diff_pct"]) < 1) == (True, True)


def test_netlist_without_capacitors_is_not_ok(final_round):
    # Arrange
    empty = final_round / "ring_vco_sch.spice"
    # Act
    r = compare_extractions(empty, empty)
    # Assert
    assert r["ok"] is False
