import pytest

from scitex_eda._tools._config import ToolchainError
from scitex_eda._tools._magic import check_log, read_drc

MINIMUM = (8, 3, 720)


def test_old_version_is_refused(recorded):
    # Arrange
    log = (recorded / "old_magic/extract.log.txt").read_text()
    # Act
    # Assert
    with pytest.raises(ToolchainError, match="8.3.678 is older"):
        check_log(log, MINIMUM)


def test_current_version_is_accepted(final_round):
    # Arrange
    log = (final_round / "2_drc.log.txt").read_text()
    # Act
    found = check_log(log, MINIMUM)
    # Assert
    assert found >= MINIMUM


def test_log_without_a_version_is_refused():
    # Arrange
    # Act
    # Assert
    with pytest.raises(ToolchainError, match="did not start"):
        check_log("", MINIMUM)


def test_clean_layout_has_no_error(final_round):
    # Arrange
    # Act
    r = read_drc(final_round / "drc_magic.rpt")
    # Assert
    assert r == dict(count=0, rules=[])


def test_thin_wire_is_reported_with_its_rule(vco_run):
    # Arrange
    # Act
    r = read_drc(vco_run / "faults/narrow/drc_magic.rpt")
    # Assert
    assert r["count"] > 0 and any("width" in rule for rule in r["rules"])


def test_cut_report_is_not_a_clean_one(final_round, tmp_path):
    # Arrange
    text = (final_round / "drc_magic.rpt").read_text()
    cut = tmp_path / "drc_magic.rpt"
    cut.write_text(text[: text.index("TOTAL_ERRORS")])
    # Act
    r = read_drc(cut)
    # Assert
    assert r["count"] is None


def test_missing_report_is_not_a_clean_one(tmp_path):
    # Arrange
    # Act
    r = read_drc(tmp_path / "none.rpt")
    # Assert
    assert r["count"] is None
