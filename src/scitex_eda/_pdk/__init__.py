"""Registry of process design kits (PDK). Everything that depends on the process lives below this folder."""

from __future__ import annotations

from ._base import Pdk

_PDKS: dict[str, Pdk] = {}


def register_pdk(name: str, pdk: Pdk) -> None:
    """Add a PDK. The name is what a requirements file writes under "pdk"."""
    if name in _PDKS:
        raise ValueError(f"PDK {name!r} is already registered")
    _PDKS[name] = pdk


def get_pdk(name: str) -> Pdk:
    if name not in _PDKS:
        raise KeyError(f"unknown PDK {name!r}; known: {', '.join(sorted(_PDKS))}")
    return _PDKS[name]


def list_pdks() -> list[str]:
    """Names of the registered PDKs."""
    return sorted(_PDKS)


from .sky130a import SKY130A  # noqa: E402

register_pdk("sky130A", SKY130A)
