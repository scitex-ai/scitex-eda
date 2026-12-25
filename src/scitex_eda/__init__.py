"""scitex-eda: from a frozen requirement to a checked analog layout, with open-source tools.

requirements -> size (ngspice) -> layout (Magic) -> DRC (Magic and KLayout) -> LVS (netgen)
-> R and C extraction -> independent test bench -> verdict with its conditions and corners.
"""

from ._circuits import list_circuits, register_circuit
from ._flow import run_faults, run_flow
from ._pdk import list_pdks, register_pdk
from ._pex import compare_extractions
from ._requirements import freeze_requirements, load_requirements
from ._result import load_result, render_table, verify_result
from ._toolchain import check_toolchain

__all__ = [
    "check_toolchain",
    "compare_extractions",
    "freeze_requirements",
    "list_circuits",
    "list_pdks",
    "load_requirements",
    "load_result",
    "register_circuit",
    "register_pdk",
    "render_table",
    "run_faults",
    "run_flow",
    "verify_result",
]
__version__ = "0.1.0"
