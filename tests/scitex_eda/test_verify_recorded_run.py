"""verify_result on a real run folder, and on copies somebody has edited."""

import json
import shutil

import pytest

from scitex_eda import load_result, verify_result


@pytest.fixture
def run(vco_run, tmp_path):
    return shutil.copytree(vco_run, tmp_path / "run")


def _edit(run, change):
    f = run / "result.json"
    r = json.loads(f.read_text())
    change(r)
    f.write_text(json.dumps(r))


def test_untouched_run_is_confirmed(run):
    # Arrange / Act
    report = verify_result(run)
    # Assert
    assert (report.ok, report.verdict, report.problems) == (True, "pass", [])


def test_edited_value_is_noticed(run):
    # Arrange
    _edit(run, lambda r: r["targets"][0].update(value=200.0))
    # Act
    report = verify_result(run)
    # Assert
    assert report.ok is False


def test_edited_verdict_is_noticed(run):
    # Arrange
    _edit(run, lambda r: r.update(verdict="fail"))
    # Act / Assert
    assert verify_result(run).ok is False


def test_layout_with_errors_is_noticed(run):
    # Arrange
    last = run / f"round{load_result(run).data['final_round']}"
    shutil.copy(run / "faults/narrow/drc_magic.rpt", last / "drc_magic.rpt")
    # Act
    report = verify_result(run)
    # Assert
    assert any("Magic report" in p for p in report.problems)


def test_changed_requirement_is_noticed(run):
    # Arrange
    f = run / "requirements.lock.json"
    f.write_text(f.read_text().replace("250", "260"))
    # Act / Assert
    assert verify_result(run).ok is False
