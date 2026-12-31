"""SKY130 (variant A): file locations, tool minimums, model files and the two layout generators.

Rule values used by the generators are facts of the SkyWater SKY130 process, published in the
open-source PDK (Apache-2.0). No PDK file is contained in this package.
"""

from __future__ import annotations

import re

from .._base import Pdk
from . import _mos_rows, _ring


def _fast_models(pdk, tc, corner):
    """Only the two transistor models used here, from the same PDK files as the full library.

    The full library takes 10 to 40 s to load, the two models 1 to 2 s. "mm" = typical plus mismatch.
    """
    c = "tt" if corner == "mm" else corner
    if c not in ("tt", "ss", "ff"):
        raise ValueError(f"no fast models for corner {corner!r}")
    base = tc.pdk_root / pdk.name
    ref = base / "libs.ref/sky130_fd_pr/spice"
    par = base / "libs.tech/ngspice/parameters"
    dev = (
        f"nfet_01v8__{c}.pm3",
        "nfet_01v8__mismatch.corner",
        f"pfet_01v8__{c}.corner",
        "pfet_01v8__mismatch.corner",
    )
    files = [ref / f"sky130_fd_pr__{f}.spice" for f in dev]
    files += [par / "lod.spice", par / "invariant.spice"]
    head = [
        f".param mc_mm_switch={int(corner == 'mm')}",
        ".param mc_pr_switch=0",
        ".option scale=1.0u",
    ]
    return "\n".join(head + [f'.include "{f}"' for f in files])


# One transistor whose gate is tied to 150 um x 150 um of metal 1 and to no diffusion.
ANTENNA_FAULT = tuple(
    line
    for box, layer in (
        ("0um 0um 1um 0.42um", "ndiff"),
        ("0.4um -0.6um 0.55um 0.6um", "poly"),
        ("0.4um 0um 0.55um 0.42um", "nfet"),
        ("0.3um 0.6um 0.65um 0.95um", "poly"),
        ("0.39um 0.69um 0.56um 0.86um", "pc"),
        ("0.3um 0.6um 0.65um 0.95um", "li"),
        ("0.39um 0.69um 0.56um 0.86um", "viali"),
        ("0.2um 0.6um 150um 150um", "m1"),
    )
    for line in (f"box {box}", f"paint {layer}")
)

SKY130A = Pdk(
    name="sky130A",
    # 8.3.678 gave wrong extracted capacitances with this PDK; 8.3.720 passes the cross-check.
    # The versions in between were not tested.
    min_magic=(8, 3, 720),
    magicrc_path="libs.tech/magic/sky130A.magicrc",
    netgen_setup_path="libs.tech/netgen/sky130A_setup.tcl",
    klayout_deck_path="libs.tech/klayout/drc/sky130A_mr.drc",
    klayout_min_rules=50,
    klayout_switches=dict(feol="true", beol="true", offgrid="true"),
    model_lib_path="libs.tech/ngspice/sky130.lib.spice",
    fet=re.compile(r"X.*fet_01v8(?:_[a-z]+)?\b"),
    corners=("tt", "ss", "ff", "sf", "fs"),
    l_min=0.15,
    avt_mv_um=5.0,  # fitted by hand to 5 sizes of a mismatch scan and 2 layouts
    antenna_fault=ANTENNA_FAULT,
    layouts=dict(mos_rows=_mos_rows, ring=_ring),
    fast_models=_fast_models,
)
