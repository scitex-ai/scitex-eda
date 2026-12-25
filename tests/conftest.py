"""Shared paths. The fixtures below scitex_eda/fixtures/recorded were written by the real programs."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def examples():
    return ROOT / "examples"


@pytest.fixture
def recorded():
    return ROOT / "tests" / "scitex_eda" / "fixtures" / "recorded"


@pytest.fixture
def vco_run(recorded):
    """A complete run of examples/vco_250MHz.yaml without the simulation files."""
    return recorded / "vco_250MHz"


@pytest.fixture
def final_round(vco_run):
    return max(vco_run.glob("round*"), key=lambda p: int(p.name[5:]))
