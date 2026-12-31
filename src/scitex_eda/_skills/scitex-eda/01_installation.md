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
| ngspice | 41 and 42 are tested | your distribution, or conda-forge |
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

## From an empty Ubuntu 24.04

Copy the blocks in this order. They need `sudo`, the internet and about 3 GB of disk.

### 1. Programs from the distribution

```bash
sudo apt-get update
sudo apt-get install -y --no-install-recommends \
    ca-certificates curl git python3 python3-venv klayout ngspice \
    build-essential m4 tcsh tcl-dev tk-dev libx11-dev libcairo2-dev libglu1-mesa-dev libncurses-dev
```

### 2. Magic and netgen, built from their repositories

Do not use the `netgen` package of a distribution or of conda-forge: it is a mesh
generator with the same name. A Magic older than 8.3.720 is refused.

```bash
mkdir -p "$HOME/eda/src"
git -C "$HOME/eda/src" clone --branch 8.3.720 https://github.com/RTimothyEdwards/magic
git -C "$HOME/eda/src" clone --branch 1.5.272 https://github.com/RTimothyEdwards/netgen
(cd "$HOME/eda/src/magic" && ./configure --prefix="$HOME/eda" && make && make install)
(cd "$HOME/eda/src/netgen" && ./configure --prefix="$HOME/eda" && make && make install)
```

### 3. scitex-eda and the SKY130 design kit

```bash
python3 -m venv "$HOME/eda/venv"
. "$HOME/eda/venv/bin/activate"
pip install scitex-eda ciel
ciel enable --pdk-family sky130 --pdk-root "$HOME/eda/pdks" 354ca965b3ea7bc881dc849e27f00d1e1d7a2376
```

### 4. Settings and check

Every new terminal needs these lines again, except the last one.

```bash
. "$HOME/eda/venv/bin/activate"
export SCITEX_EDA_PDK_ROOT="$HOME/eda/pdks"
export SCITEX_EDA_MAGIC="$HOME/eda/bin/magic"
export SCITEX_EDA_NETGEN="$HOME/eda/bin/netgen"
scitex-eda toolchain check                     # must end with "ok"
```
