# SciTeX EDA (<code>scitex-eda</code>)

<p align="center">
  <a href="https://scitex.ai">
    <img src="https://raw.githubusercontent.com/scitex-ai/scitex-eda/main/docs/scitex-icon-navy-inverted.png" alt="SciTeX" width="80">
  </a>
</p>

<p align="center"><b>Write down what a small circuit on a chip has to do. scitex-eda draws the circuit and tests the drawing. If the circuit misses the goal, it changes the sizes and tries again, and if no try works, it says so.</b></p>

<p align="center">EDA is short for <i>electronic design automation</i>: software for designing chips.</p>

<p align="center">
  <a href="https://scitex-eda.readthedocs.io/">Full Documentation</a> · <code>uv pip install scitex-eda</code>
</p>

<!-- scitex-badges:start -->
<p align="center">
  <a href="https://pypi.org/project/scitex-eda/"><img src="https://img.shields.io/pypi/v/scitex-eda?label=pypi" alt="pypi"></a>
  <a href="https://pypi.org/project/scitex-eda/"><img src="https://img.shields.io/pypi/pyversions/scitex-eda?label=python" alt="python"></a>
  <a href="https://scitex-eda.readthedocs.io/en/latest/"><img src="https://img.shields.io/readthedocs/scitex-eda?label=docs" alt="docs"></a>
</p>
<p align="center">
  <a href="https://github.com/scitex-ai/scitex-eda/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/scitex-ai/scitex-eda/ci.yml?branch=develop&label=tests" alt="tests"></a>
  <a href="https://codecov.io/gh/scitex-ai/scitex-eda"><img src="https://img.shields.io/codecov/c/github/scitex-ai/scitex-eda/develop?label=cov" alt="cov"></a>
</p>
<!-- scitex-badges:end -->

![You write the goal, the tool draws the circuit, the tool tests it](https://raw.githubusercontent.com/scitex-ai/scitex-eda/main/docs/overview.png)

- **For whom:** people who design or study chips, and AI agents such as Claude Code and Codex that work for them.
- **What you get:** a drawing of the circuit in the file format chip factories use, and a report of every test, passed or failed.
- **What you do not get:** a chip. No circuit from this tool has been manufactured yet; all tests are computer simulations.

Everything below is for circuit designers.

![A requirement becomes a layout, is checked, and is judged by a separate test bench](https://raw.githubusercontent.com/scitex-ai/scitex-eda/main/docs/flow.png)

---

## Problem and Solution

| # | Problem | Solution |
|---|---------|----------|
| 1 | **Targets move** while a design is being tuned. | **Frozen requirement**: its SHA-256 stands in every result. |
| 2 | **The designer is also the judge.** | **Separate test bench**: it imports no design code and gets only the extracted netlist and the requirement. Simulator and models are the same. |
| 3 | **A checker that finds nothing** may be a checker that did not run. | **Planted faults**: every run that reaches layout draws five errors on purpose and fails if one is not found. |
| 4 | **"It passed"** hides the conditions. | **Conditions and corners** are printed with every verdict. |

## Results

Every number comes from the layout after extraction. It is simulation, not silicon.

<!-- results:start (scripts/results_table.py) -->
| Requirement | Target | Standard: tt, 27 °C, 1.8 V | Slow: ss, 100 °C, 1.62 V | Fast: ff, −40 °C, 1.98 V | Verdict |
|---|---|---|---|---|---|
| **Sized for the standard condition** | | | | | |
| vco_250MHz | frequency 242.5 to 257.5 MHz | 250.9 MHz | 160.1 MHz, tunes 3 to 555 MHz | 371.1 MHz, tunes 3 to 1854 MHz | pass |
| vco_400MHz | frequency 388 to 412 MHz | 397.9 MHz | 270.8 MHz, tunes 7 to 769 MHz | 543.1 MHz, tunes 4 to 2813 MHz | pass |
| tx_300mV | single-ended swing 270 to 330 mV, differential eye ≥ 480 mV | 287.2 mV, 573.7 mV | **210.7 mV (missed)**, **420.6 mV (missed)** | 308.5 mV, 616.5 mV | pass |
| tx_400mV | single-ended swing 360 to 440 mV, differential eye ≥ 640 mV | 372.8 mV, 743.8 mV | **286.1 mV (missed)**, **570.6 mV (missed)** | 394 mV, 786.7 mV | pass |
| rx_20mV | decision delay ≤ 300 ps, offset -5 to 5 mV, offset sigma ≤ 6 mV | 291.2 ps, 1 mV, offset sigma 4.7 ± 0.5 mV | **487.7 ps (missed)**, 0.75 mV | 192.7 ps, 1.5 mV | pass |
| rx_10mV | decision delay ≤ 400 ps, offset -5 to 5 mV, offset sigma ≤ 5 mV | 341.3 ps, -0.75 mV, offset sigma 4.3 ± 0.5 mV | **583.8 ps (missed)**, -0.75 mV | 225.5 ps, -0.75 mV | pass |
| charge_pump_100uA | up/down difference ≤ 5 %, current error ≤ 10 % | 2.959 %, 3.561 % | **35.23 % (missed)**, **30.28 % (missed)** | 1.177 %, 1.658 % | pass |
| charge_pump_200uA | up/down difference ≤ 3 %, current error ≤ 10 % | 2.614 %, 1.85 % | **20.25 % (missed)**, **17.99 % (missed)** | 1.002 %, 1.112 % | pass |
| **Sized for all corners** | | | | | |
| tx_300mV_corners | single-ended swing 270 to 330 mV, differential eye ≥ 480 mV | 296.2 mV, 589.9 mV | 278.7 mV, 553.1 mV | 304.2 mV, 606.2 mV | pass |
| tx_400mV_corners | single-ended swing 360 to 440 mV, differential eye ≥ 640 mV | 414.5 mV, 822.4 mV | 386 mV, 762.2 mV | 425.2 mV, 844.5 mV | pass |
| rx_20mV_corners | decision delay ≤ 300 ps, offset -5 to 5 mV, offset sigma ≤ 6 mV | no size found | | | **fail** |
| rx_10mV_corners | decision delay ≤ 400 ps, offset -5 to 5 mV, offset sigma ≤ 5 mV | no size found | | | **fail** |
| charge_pump_100uA_corners | up/down difference ≤ 5 %, current error ≤ 10 % | 3.068 %, 2.832 % | 4.448 %, 4.197 % | 2.749 %, 2.444 % | pass |
| charge_pump_200uA_corners | up/down difference ≤ 3 %, current error ≤ 10 % | no size found | | | **fail** |
<!-- results:end -->

- **Verdict**: the first group is judged at the standard condition only, the second
  at all three. "Missed" marks a value outside the target. "Pass" also needs clean
  DRC and LVS and all planted faults found.
- **Oscillators**: the frequency is at 0.9 V control voltage. At the corners the
  target has to lie inside the tuning range (0.6 V up to the supply).
  "No steady oscillation measured" in the log of a run means that the bench got no
  frequency for that size. It does not prove that the ring stands still.
- **Charge pumps**: largest difference of up and down current from 0.4 to 1.4 V
  output. These examples set no target for start-up, short pulses or random
  mismatch, so those three were not checked.
- **Slicers and drivers**: 1 Gb/s. Offset is measured in 0.5 mV steps, its sigma
  from 40 random draws at the standard condition.

Every load and bias is in the files in [`examples/`](https://github.com/scitex-ai/scitex-eda/tree/main/examples).

## Installation

```bash
uv pip install scitex-eda
```

Magic, KLayout, netgen, ngspice and the SKY130 PDK are installed separately:
[which versions, and from where](https://github.com/scitex-ai/scitex-eda/blob/main/src/scitex_eda/_skills/scitex-eda/01_installation.md).
Then:

```bash
export SCITEX_EDA_PDK_ROOT=/path/to/pdks   # the folder that contains sky130A
scitex-eda toolchain check                 # must end with "ok"
```

## Quick Start

```bash
curl -O https://raw.githubusercontent.com/scitex-ai/scitex-eda/main/examples/vco_250MHz.yaml
scitex-eda requirements freeze vco_250MHz.yaml -o vco.lock.json
scitex-eda flow execute vco.lock.json --run-dir runs/vco --jobs 4   # about 10 minutes
scitex-eda result show runs/vco
```

For another frequency, copy the file, change `name` and `f_mhz`, freeze it to a new
lock file and run it into a new folder.

## Architecture

```mermaid
flowchart LR
    A["AI agent or person"] --> I["CLI, Python"] --> F["Flow"]
    F --> C["Circuits"] & P["PDK"] & T["EDA programs"] & B["Test benches"]
    P --> B
    F --> J["result.json"]
```

Circuits and PDKs are registered records, so another one can be added without
changing the flow: [how](https://github.com/scitex-ai/scitex-eda/blob/main/src/scitex_eda/_skills/scitex-eda/13_extending.md).

## Three Interfaces

| Interface | Entry point |
|---|---|
| CLI | `scitex-eda` ([commands](https://github.com/scitex-ai/scitex-eda/blob/main/src/scitex_eda/_skills/scitex-eda/04_cli-reference.md)) |
| Python API | `scitex_eda` ([example](https://github.com/scitex-ai/scitex-eda/blob/main/src/scitex_eda/_skills/scitex-eda/03_python-api.md)) |
| Skills | `scitex-eda skills install ~/.claude/skills` for Claude Code; [Codex](https://github.com/scitex-ai/scitex-eda/blob/main/src/scitex_eda/_skills/scitex-eda/12_codex.md). Both follow the same [operating procedure](https://github.com/scitex-ai/scitex-eda/blob/main/src/scitex_eda/_skills/scitex-eda/10_operating-procedure.md). |

## Limits

- Four circuit types: ring oscillator, transmit driver, clocked slicer, charge
  pump. No complete PLL or SerDes.
- Three of the fourteen examples end without a size: the 200 µA charge pump and
  both slicers, when sized for all corners.
- Only SKY130 has been run. Another process needs its own layout generators.
- Noise, jitter from noise and ageing are not simulated.

[All limitations](https://github.com/scitex-ai/scitex-eda/blob/main/src/scitex_eda/_skills/scitex-eda/30_limitations.md)

## Environment Variables

| Variable | Purpose |
|---|---|
| `SCITEX_EDA_PDK_ROOT` | folder that contains `sky130A` (required) |
| `SCITEX_EDA_MAGIC`, `SCITEX_EDA_KLAYOUT`, `SCITEX_EDA_NETGEN`, `SCITEX_EDA_NGSPICE` | program, if it is not on the `PATH` |

## SciTeX Ecosystem

```mermaid
flowchart LR
    Agent["scitex-agent-container"] -->|runs the agent| This["<b>scitex-eda</b>"]
    This -->|result.json| Clew["scitex-clew"]
```

- **scitex-agent-container** runs Claude Code or Codex in a container.
- **scitex-clew** records which file came from which run.

Both are optional; `scitex-eda` does not depend on them.

## Part of SciTeX

`scitex-eda` is part of [**SciTeX**](https://scitex.ai).

>Four Freedoms for Scientific Research
>
>0. The freedom to **run** your research anywhere — your machine, your terms.
>1. The freedom to **study** how every step works — from raw data to final manuscript.
>2. The freedom to **redistribute** your workflows, not just your papers.
>3. The freedom to **modify** any module and share improvements with the community.
>
>License: `AGPL-3.0-only`. The EDA programs and the PDK are not included and keep their own licences: [THIRD_PARTY.md](https://github.com/scitex-ai/scitex-eda/blob/main/THIRD_PARTY.md).

---

<p align="center">
  <a href="https://scitex.ai" target="_blank"><img src="https://raw.githubusercontent.com/scitex-ai/scitex-eda/main/docs/scitex-icon-navy-inverted.png" alt="SciTeX" width="40"/></a>
</p>
