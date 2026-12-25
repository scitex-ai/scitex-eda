"""Runs the real programs. Skipped unless SCITEX_EDA_PDK_ROOT is set.

python -m pytest -m eda tests/integration        # about 5 minutes
"""

import os

import pytest

from scitex_eda import freeze_requirements, run_flow, verify_result

pytestmark = [
    pytest.mark.eda,
    pytest.mark.skipif("SCITEX_EDA_PDK_ROOT" not in os.environ, reason="no PDK configured"),
]


def test_oscillator_from_requirement_to_verified_result(examples, tmp_path):
    # Arrange
    lock = freeze_requirements(examples / "vco_250MHz.yaml", tmp_path / "vco.lock.json")
    # Act
    result = run_flow(lock.path, tmp_path / "run", jobs=4)
    # Assert
    assert (result.verdict, verify_result(tmp_path / "run").ok) == ("pass", True)
