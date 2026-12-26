import copy
import json
import shutil
from pathlib import Path

import pytest

from scitex_eda import load_result, render_table, verify_result
from scitex_eda._physical import judge_faults
from scitex_eda._result import ResultError, describe, judge

RECORDED_VCO = Path(__file__).parent / "fixtures" / "recorded" / "vco_250MHz"


def _result():
    t = dict(name="frequency", value=250.9, op="within", limit=[242.5, 257.5], unit="MHz", met=True)
    miss = dict(t, value=160.1, met=False)
    ok = dict(ok=True)
    faults = dict(ok, narrow=dict(magic=2, klayout=2))
    r = dict(
        schema="scitex-eda/result/v1", name="v", circuit="ring_vco", pdk="sky130A",
        conditions=dict(corner="tt", temp_c=27, vdd_v=1.8), targets=[t],
        before_layout=dict(checks=[t]), after_layout=dict(checks=[t]),
        corners=dict(slow=dict(corner="ss", temp_c=100, vdd_v=1.62, judge="report",
                               checks=[miss], values_met=False, met=False)),
        checks=dict(magic_version=ok, drc=dict(ok, magic=0, klayout=0), lvs=ok,
                    pex_consistency=ok, planted_faults=faults),
        rounds=[{}],
    )  # fmt: skip
    r["verdict"], r["reason"] = judge(r)
    return r


def test_all_met_is_a_pass():
    # Arrange
    # Act
    verdict = _result()["verdict"]
    # Assert
    assert verdict == "pass"


@pytest.mark.parametrize(
    "name", ["magic_version", "drc", "lvs", "pex_consistency", "planted_faults"]
)
def test_any_failed_check_is_a_fail(name):
    # Arrange
    r = _result()
    r["checks"][name] = dict(ok=False)
    # Act
    verdict, reason = judge(r)
    # Assert
    assert (verdict, name in reason) == ("fail", True)


@pytest.mark.parametrize("name", ["drc", "lvs", "pex_consistency", "planted_faults"])
def test_any_check_not_run_is_incomplete(name):
    # Arrange
    r = _result()
    r["checks"][name] = None
    # Act
    verdict, _ = judge(r)
    # Assert
    assert verdict == "incomplete"


def test_missed_judged_corner_is_a_fail():
    # Arrange
    r = _result()
    r["corners"]["slow"]["judge"] = "target"
    # Act
    verdict, reason = judge(r)
    # Assert
    assert (verdict, "slow" in reason) == ("fail", True)


def test_result_without_targets_is_not_a_pass():
    # Arrange
    r = dict(_result(), targets=[])
    # Act
    verdict, _ = judge(r)
    # Assert
    assert verdict == "fail"


def test_text_shows_the_missed_corner_of_a_pass():
    # Arrange
    r = _result()
    # Act
    text = describe(r)
    # Assert
    assert "PASS" in text and "ss 100 C 1.62 V" in text and "MISSED" in text


def test_table_shows_the_missed_corner_of_a_pass(tmp_path):
    # Arrange
    (tmp_path / "result.json").write_text(json.dumps(_result()))
    # Act
    row = render_table([tmp_path]).splitlines()[-1]
    # Assert
    assert "pass at tt 27 C 1.8 V" in row and "160.1 MHz MISSED" in row


@pytest.mark.parametrize("key", ["conditions", "corners"])
def test_result_without_conditions_or_corners_is_refused(tmp_path, key):
    # Arrange
    r = copy.deepcopy(_result())
    r[key] = {}
    (tmp_path / "result.json").write_text(json.dumps(r))
    # Act
    # Assert
    with pytest.raises(ResultError):
        load_result(tmp_path)


# ---- verify_result on a real run folder, and on copies somebody has edited


@pytest.fixture
def run(vco_run, tmp_path):
    return shutil.copytree(vco_run, tmp_path / "run")


def _edit(run, change):
    f = run / "result.json"
    r = json.loads(f.read_text())
    change(r)
    f.write_text(json.dumps(r))


def test_untouched_run_is_confirmed(run):
    # Arrange
    # Act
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
    # Act
    # Assert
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
    # Act
    # Assert
    assert verify_result(run).ok is False


@pytest.mark.parametrize(
    "inside, words", [(True, "target inside, met"), (False, "target NOT inside, MISSED")]
)
def test_text_says_whether_the_target_is_inside_the_tuning_range(inside, words):
    # Arrange
    r = json.loads((RECORDED_VCO / "result.json").read_text())
    r["corners"]["slow"]["covers_target"] = inside
    # Act
    line = next(x for x in describe(r).splitlines() if "(slow, tuning_range)" in x)
    # Assert
    assert words in line and "160.1 MHz at the standard control voltage" in line


@pytest.mark.parametrize("markers, found", [(6, True), (0, False), (None, False)])
def test_planted_antenna_fault_has_to_be_found(markers, found):
    # Arrange
    faults = json.loads((RECORDED_VCO / "result.json").read_text())["checks"]["planted_faults"]
    faults["antenna"] = dict(magic=markers)
    # Act
    ok = judge_faults(faults)
    # Assert
    assert ok is found
