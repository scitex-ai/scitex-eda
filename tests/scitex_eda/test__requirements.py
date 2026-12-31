import json

import pytest
import yaml

from scitex_eda import freeze_requirements, load_requirements
from scitex_eda._requirements import RequirementsError, load_frozen, validate


def _data(examples, name="vco_250MHz"):
    return yaml.safe_load((examples / f"{name}.yaml").read_text())


def test_every_example_is_valid(examples):
    # Arrange
    files = sorted(examples.glob("*.yaml"))
    # Act
    problems = {f.name: validate(yaml.safe_load(f.read_text())) for f in files}
    # Assert
    assert files and problems == {f.name: [] for f in files}


def test_hash_ignores_layout_and_key_order(examples, tmp_path):
    # Arrange
    data = _data(examples)
    other = tmp_path / "reordered.json"
    other.write_text(json.dumps(dict(reversed(list(data.items())))))
    # Act
    a, b = load_requirements(examples / "vco_250MHz.yaml"), load_requirements(other)
    # Assert
    assert a.sha256 == b.sha256


def test_changed_target_gives_another_hash(examples):
    # Arrange
    a = load_requirements(examples / "vco_250MHz.yaml")
    # Act
    b = load_requirements(examples / "vco_400MHz.yaml")
    # Assert
    assert a.sha256 != b.sha256


def test_frozen_file_edited_afterwards_is_refused(examples, tmp_path):
    # Arrange
    lock = freeze_requirements(examples / "vco_250MHz.yaml", tmp_path / "v.lock.json").path
    lock.write_text(lock.read_text().replace('"f_tol": 0.03', '"f_tol": 0.3'))
    # Act
    # Assert
    with pytest.raises(RequirementsError, match="changed after freezing"):
        load_frozen(lock)


def test_unfrozen_file_is_refused(examples, tmp_path):
    # Arrange
    plain = tmp_path / "plain.json"
    plain.write_text(json.dumps(_data(examples)))
    # Act
    # Assert
    with pytest.raises(RequirementsError, match="not frozen"):
        load_frozen(plain)


def test_freezing_other_content_over_an_existing_file_is_refused(examples, tmp_path):
    # Arrange
    out = tmp_path / "v.lock.json"
    freeze_requirements(examples / "vco_250MHz.yaml", out)
    # Act
    # Assert
    with pytest.raises(RequirementsError, match="new file name"):
        freeze_requirements(examples / "vco_400MHz.yaml", out)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d["targets"].pop("f_tol"), "targets: missing 'f_tol'"),
        (lambda d: d["targets"].update(f_tolerance=1), "targets: unknown 'f_tolerance'"),
        (lambda d: d["targets"].update(f_mhz="250"), "targets: 'f_mhz' must be a number"),
        (lambda d: d.update(corners=[]), "corners: at least one"),
        (lambda d: d["corners"][0].update(corner="xx"), "corner must be one of"),
        (lambda d: d["corners"][0].update(judge="maybe"), "judge must be one of"),
        (lambda d: d.update(checks={"pex_c_agreement_max": 0.2}), "never looser"),
        (lambda d: d.update(circuit="opamp"), "unknown circuit 'opamp'"),
        (lambda d: d.update(pdk="xyz"), "unknown PDK 'xyz'"),
        (lambda d: d.update(name="../up"), "name: use letters"),
        (lambda d: d.update(search={"max_rounds": 0}), "max_rounds must be 1 to 20"),
    ],
)
def test_wrong_requirements_are_named(examples, change, message):
    # Arrange
    data = _data(examples)
    change(data)
    # Act
    problems = validate(data)
    # Assert
    assert any(message in p for p in problems), problems


def test_tuning_range_needs_a_circuit_that_has_one(examples):
    # Arrange
    data = _data(examples, "tx_300mV")
    data["corners"][0]["judge"] = "tuning_range"
    # Act
    problems = validate(data)
    # Assert
    assert problems == ["corners[0]: tx_driver has no tuning range"]


def test_optional_startup_target_is_accepted(examples):
    # Arrange
    data = _data(examples, "charge_pump_100uA")
    data["targets"]["startup_us"] = 2
    # Act
    problems = validate(data)
    # Assert
    assert problems == []


def test_startup_target_of_zero_is_refused(examples):
    # Arrange
    data = _data(examples, "charge_pump_100uA")
    data["targets"]["startup_us"] = 0
    # Act
    problems = validate(data)
    # Assert
    assert problems == ["targets: 'startup_us' must be larger than 0"]


def _pump(examples, corner="tt", runs=40, **targets):
    d = _data(examples, "charge_pump_100uA")
    d["conditions"].update({k: targets.pop(k) for k in ("pulse_ns", "period_ns") if k in targets})
    d["targets"].update(targets)
    d["conditions"]["corner"] = corner
    d["search"] = dict(mismatch_runs=runs)
    return d


@pytest.mark.parametrize(
    "change, word",
    [
        (dict(pulse_charge_max=10), "at most 1"),
        (dict(mismatch_yield_min=90), "at most 1"),
        (dict(mismatch_max=5), "at most 1"),
        (dict(i_tol=10), "at most 1"),
        (dict(v_lo_v=1.4, v_hi_v=0.4), "v_lo_v < v_hi_v"),
        (dict(v_hi_v=1.9), "v_lo_v < v_hi_v"),
        (dict(pulse_ns=100, period_ns=10), "must fit"),
        (dict(startup_us=float("inf")), "finite"),
        (dict(mismatch_yield_min=0.9, runs=1), "at least 20"),
        (dict(runs=0), "whole number"),
        (dict(mismatch_yield_min=0.9, corner="ss"), "corner tt only"),
    ],
)
def test_a_target_that_would_judge_nothing_is_refused(examples, change, word):
    # Arrange
    data = _pump(examples, **change)
    # Act
    problems = validate(data)
    # Assert
    assert len(problems) == 1 and word in problems[0]


def test_optional_pump_targets_are_accepted(examples):
    # Arrange
    data = _pump(examples, pulse_charge_max=0.1, mismatch_yield_min=0.9, startup_us=5)
    # Act
    problems = validate(data)
    # Assert
    assert problems == []
