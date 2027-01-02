# External programs and data

None of these are contained in this package. You install them, and scitex-eda
starts them as separate programs or reads their files by path.

| Item | Licence | Licence text |
|---|---|---|
| Magic | permissive notice of the University of California | [LICENSE](https://github.com/RTimothyEdwards/magic/blob/master/LICENSE) |
| netgen (LVS) | GPL; the source files say "any version", `Copying` holds version 1 | [Copying](https://github.com/RTimothyEdwards/netgen/blob/master/Copying) |
| KLayout | GPL version 2 or later by its source files; the repository's `LICENSE` is version 3 | [licence page](https://www.klayout.de/license.html), [LICENSE](https://github.com/KLayout/klayout/blob/master/LICENSE) |
| ngspice | modified BSD, some parts LGPL, GPL and MPL | [COPYING](https://sourceforge.net/p/ngspice/ngspice/ci/master/tree/COPYING) |
| SKY130 rule deck for KLayout (`sky130A_mr.drc`) | GPL version 3, stated in the file | installed with the PDK |
| SKY130 PDK, open_pdks | Apache-2.0 | [skywater-pdk](https://github.com/google/skywater-pdk/blob/main/LICENSE), [open_pdks](https://github.com/RTimothyEdwards/open_pdks/blob/master/LICENSE) |

Python packages it installs: click (BSD-3-Clause), numpy (BSD-3-Clause; its wheels hold
parts under other licences, listed in their licence files), PyYAML (MIT).

## What is contained

No model file, technology file, rule deck or program code of others is included in
the package or the tests.

| Files | Written by | Contains | Licence |
|---|---|---|---|
| `src/scitex_eda/_pdk/sky130a/` | this project | rule values and layer and device names of the SKY130 process | AGPL-3.0-only; the names and values are from the PDK, Apache-2.0, Copyright The SkyWater PDK Authors |
| `tests/scitex_eda/fixtures/recorded/**/*.spice` | Magic, `*_sch.spice` this project | netlists of our own circuits, with SKY130 device names | as above |
| `.../drc_magic.rpt`, `*.log.txt` | Magic | results for our own circuits; rule names from `sky130A.tech` | Apache-2.0, Copyright 2020 R. Timothy Edwards |
| `.../drc_klayout.lyrdb` | KLayout | results for our own circuits; only the names of the rules, their descriptions are removed | AGPL-3.0-only |
| `.../lvs.rpt` | netgen | comparison of our own circuits | AGPL-3.0-only |
| `docs/scitex-*.png` | SciTeX | logo | SciTeX |
