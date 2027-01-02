from types import SimpleNamespace

from scitex_eda._tools._klayout import drc, read_drc

MIN_RULES = 100


def test_clean_layout_has_no_error_and_every_rule_ran(final_round):
    # Arrange
    # Act
    r = read_drc(final_round / "drc_klayout.lyrdb", MIN_RULES)
    # Assert
    assert r["count"] == 0 and r["rules_run"] >= MIN_RULES


def test_thin_wire_is_reported(vco_run):
    # Arrange
    # Act
    r = read_drc(vco_run / "faults/narrow/drc_klayout.lyrdb", MIN_RULES)
    # Assert
    assert r["count"] > 0 and any("m1.1" in rule for rule in r["rules"])


def test_deck_that_ran_too_few_rules_is_not_clean(final_round):
    # Arrange
    # Act
    r = read_drc(final_round / "drc_klayout.lyrdb", 10_000)
    # Assert
    assert r["count"] is None


def test_missing_report_is_not_clean(tmp_path):
    # Arrange
    # Act
    r = read_drc(tmp_path / "none.lyrdb", MIN_RULES)
    # Assert
    assert r["count"] is None


def test_a_report_of_a_crashed_run_is_not_clean(final_round, tmp_path):
    # Arrange
    tool = tmp_path / "klayout"
    clean = final_round / "drc_klayout.lyrdb"
    tool.write_text(f"#!/bin/sh\ncp '{clean}' drc_klayout.lyrdb\nkill -9 $$\n")
    tool.chmod(0o755)
    pdk = SimpleNamespace(
        klayout_switches={}, klayout_deck=lambda tc: "deck", env=lambda tc: {},
        klayout_min_rules=MIN_RULES,
    )  # fmt: skip
    # Act
    r = drc(SimpleNamespace(klayout=tool), pdk, tmp_path, "x")
    # Assert
    assert r["count"] is None
