# scitex-eda

[![PyPI](https://img.shields.io/pypi/v/scitex-eda)](https://pypi.org/project/scitex-eda/)
[![CI](https://github.com/scitex-ai/scitex-eda/actions/workflows/ci.yml/badge.svg)](https://github.com/scitex-ai/scitex-eda/actions/workflows/ci.yml)
[![Python](https://img.shields.io/pypi/pyversions/scitex-eda)](https://pypi.org/project/scitex-eda/)
[![License](https://img.shields.io/badge/license-AGPL--3.0-blue)](https://github.com/scitex-ai/scitex-eda/blob/main/LICENSE)

**From a written requirement to a checked analog layout, with open-source EDA
programs on the SKY130 process.** Made to be run by AI agents such as Claude Code
and Codex, or by hand.

![A requirement becomes a layout, is checked by DRC, LVS and extraction, and is judged by a separate test bench](https://raw.githubusercontent.com/scitex-ai/scitex-eda/main/docs/flow.png)

- **The requirement is frozen first.** Its SHA-256 stands in every result.
- **The judge is separate.** The test bench shares no code with the design and
  sees only the extracted netlist.
- **The checks are checked.** Every run plants four faults. If one is not found,
  the run fails.
- **A verdict never stands alone.** It is printed with its conditions and corners.

## Results

Every number comes from the layout after extraction (simulation, not silicon).

<!-- results:start (scripts/results_table.py) -->
<!-- results:end -->

The first group is sized for the standard condition only, and its slow corner is
missed. The group "for all corners" is the same requirement with the corners as
targets.

## Use

```bash
pip install scitex-eda
scitex-eda toolchain check          # Magic, KLayout, netgen, ngspice and the PDK
```

The four programs and the PDK are installed separately:
[installation](https://github.com/scitex-ai/scitex-eda/blob/main/src/scitex_eda/_skills/scitex-eda/01_installation.md).

```bash
scitex-eda requirements freeze examples/vco_250MHz.yaml -o vco.lock.json
scitex-eda flow run vco.lock.json --run-dir runs/vco --jobs 4
scitex-eda result show runs/vco
```

For another frequency, change `f_mhz` in a copy of the file and run again.
All example requirements are in
[`examples/`](https://github.com/scitex-ai/scitex-eda/tree/main/examples).

**With an AI agent:** `scitex-eda skills install ~/.claude/skills` for Claude Code;
for Codex see
[the Codex page](https://github.com/scitex-ai/scitex-eda/blob/main/src/scitex_eda/_skills/scitex-eda/12_codex.md).
Both follow the same
[operating procedure](https://github.com/scitex-ai/scitex-eda/blob/main/src/scitex_eda/_skills/scitex-eda/10_operating-procedure.md).

## Limits

- Four circuit types: ring oscillator, transmit driver, clocked slicer, charge
  pump. No complete PLL or SerDes.
- Only SKY130 has been run. Another process needs its own layout generators.
- Noise, jitter from noise and ageing are not simulated.

[All limitations](https://github.com/scitex-ai/scitex-eda/blob/main/src/scitex_eda/_skills/scitex-eda/30_limitations.md)

## Licence

AGPL-3.0-only. The EDA programs and the PDK keep their own licences and are not
included: [THIRD_PARTY.md](https://github.com/scitex-ai/scitex-eda/blob/main/THIRD_PARTY.md).
