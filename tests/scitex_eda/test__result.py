import copy
import json

import pytest

from scitex_eda import load_result, render_table
from scitex_eda._result import ResultError, describe, judge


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
    # Arrange / Act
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
    # Act / Assert
    with pytest.raises(ResultError):
        load_result(tmp_path)
