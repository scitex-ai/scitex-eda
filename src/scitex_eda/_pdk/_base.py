"""What the flow needs to know about a process."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType


@dataclass(frozen=True)
class Pdk:
    """One process. Paths are relative to <PDK root>/<name>; the PDK itself is not shipped."""

    name: str
    min_magic: tuple[int, int, int]
    magicrc_path: str
    netgen_setup_path: str
    klayout_deck_path: str
    klayout_min_rules: int
    klayout_switches: dict
    model_lib_path: str
    fet: re.Pattern  # a transistor line in an extracted netlist
    corners: tuple[str, ...]
    l_min: float  # shortest gate, um
    avt_mv_um: float  # offset voltage coefficient used for sizing only
    antenna_fault: tuple[str, ...]  # Magic commands: one gate with far too much metal on it
    layouts: dict[str, ModuleType] = field(default_factory=dict)
    fast_models: object = None  # corner -> model lines, or None

    def _file(self, tc, rel) -> Path:
        return tc.pdk_root / self.name / rel

    def magicrc(self, tc) -> Path:
        return self._file(tc, self.magicrc_path)

    def netgen_setup(self, tc) -> Path:
        return self._file(tc, self.netgen_setup_path)

    def klayout_deck(self, tc) -> Path:
        return self._file(tc, self.klayout_deck_path)

    def model_lib(self, tc) -> Path:
        return self._file(tc, self.model_lib_path)

    def files(self, tc) -> list[Path]:
        """Files that must exist before a flow may start."""
        return [
            self.magicrc(tc),
            self.netgen_setup(tc),
            self.klayout_deck(tc),
            self.model_lib(tc),
        ]

    def env(self, tc) -> dict:
        return dict(PDK_ROOT=str(tc.pdk_root), PDK=self.name)

    def model_lines(self, tc, corner: str) -> str:
        """The PDK's library at a corner; "<corner>_fast" loads only the device models in use."""
        base = corner.removesuffix("_fast")
        if corner != base:
            return self.fast_models(self, tc, base)
        if base not in self.corners:
            raise ValueError(f"{self.name} has no corner {corner!r}")
        return f'.lib "{self.model_lib(tc)}" {base}'
