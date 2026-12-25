# External programs and data

None of these are contained in this package. You install them, and scitex-eda
starts them as separate programs or reads their files by path.

| Item | Licence | Licence text |
|---|---|---|
| Magic | permissive notice of the University of California | [LICENSE](https://github.com/RTimothyEdwards/magic/blob/master/LICENSE) |
| netgen (LVS) | GPL, `Copying` holds version 1 | [Copying](https://github.com/RTimothyEdwards/netgen/blob/master/Copying) |
| KLayout | GPL; the project page says version 2 or later, the repository holds version 3 | [licence page](https://www.klayout.de/license.html), [LICENSE](https://github.com/KLayout/klayout/blob/master/LICENSE) |
| ngspice | modified BSD, some parts LGPL, GPL and MPL | [COPYING](https://sourceforge.net/p/ngspice/ngspice/ci/master/tree/COPYING) |
| SKY130 PDK, open_pdks | Apache-2.0 | [skywater-pdk](https://github.com/google/skywater-pdk/blob/main/LICENSE), [open_pdks](https://github.com/RTimothyEdwards/open_pdks/blob/master/LICENSE) |

Python packages it installs: click (BSD-3-Clause), numpy (BSD-3-Clause), PyYAML (MIT).

**SKY130 content.** The layout generators use rule values and layer names of the
SKY130 process. `tests/scitex_eda/fixtures/recorded/` holds reports and netlists that the
programs wrote for our own circuits. They contain device names and rule names of the
open-source PDK, Copyright The SkyWater PDK Authors, Apache-2.0. No model file,
technology file or rule deck is included.
