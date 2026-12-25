---
description: |
  [TOPIC] Installation
  [DETAILS] Install scitex-eda, the four external programs and the SKY130 PDK, then check them.
tags: [scitex-eda-installation]
---

# Installation

```bash
uv pip install scitex-eda
```

The programs and the PDK are not part of the package. Install them yourself:

| What | Version | Where from |
|---|---|---|
| Magic | **8.3.720 or newer** | <https://github.com/RTimothyEdwards/magic> (`./configure --prefix=... && make && make install`) |
| KLayout | with Ruby support; 0.28.16 is tested | your distribution's package, or <https://www.klayout.de/build.html> |
| netgen (LVS) | 1.5; 1.5.272 is tested | <https://github.com/RTimothyEdwards/netgen> |
| ngspice | 41 is tested | your distribution, or conda-forge |
| SKY130 PDK | open_pdks `354ca965b3ea7bc881dc849e27f00d1e1d7a2376` is tested | <https://github.com/fossi-foundation/ciel> or <https://github.com/RTimothyEdwards/open_pdks> |

- **An older Magic is refused.** 8.3.678 gave wrong capacitances with this PDK.
- **The KLayout from conda-forge has no Ruby** and cannot run the PDK's rule
  deck. The flow then reports the check as not run and never as passed.
- `netgen` on conda-forge is a mesh generator with the same name, not this one.

```bash
export SCITEX_EDA_PDK_ROOT=/path/to/pdks       # the folder that contains sky130A
export SCITEX_EDA_MAGIC=/path/to/magic         # only for programs that are not on the PATH
scitex-eda toolchain check                     # must end with "ok"
```
