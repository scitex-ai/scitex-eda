"""Registry of circuit types."""

from __future__ import annotations

from . import charge_pump, ring_vco, rx_slicer, tx_driver
from ._base import Circuit, Context

__all__ = ["Circuit", "Context", "get_circuit", "list_circuits", "register_circuit"]

_CIRCUITS: dict[str, Circuit] = {}


def register_circuit(name: str, circuit: Circuit) -> None:
    """Add a circuit type. The name is what a requirements file writes under "circuit"."""
    if name in _CIRCUITS:
        raise ValueError(f"circuit {name!r} is already registered")
    _CIRCUITS[name] = circuit


def get_circuit(name: str) -> Circuit:
    if name not in _CIRCUITS:
        raise KeyError(f"unknown circuit {name!r}; known: {', '.join(sorted(_CIRCUITS))}")
    return _CIRCUITS[name]


def list_circuits() -> list[str]:
    """Names of the registered circuit types."""
    return sorted(_CIRCUITS)


for _m in (ring_vco, tx_driver, rx_slicer, charge_pump):
    register_circuit(_m.CIRCUIT.name, _m.CIRCUIT)
