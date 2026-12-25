# SciTeX EDA (<code>scitex-eda</code>)

<p align="center">
  <a href="https://scitex.ai">
    <img src="https://raw.githubusercontent.com/scitex-ai/scitex-eda/main/docs/scitex-icon-navy-inverted.png" alt="SciTeX" width="80">
  </a>
</p>

<p align="center"><b>From a written requirement to a checked analog layout, with open-source EDA programs on SKY130. Made for AI agents such as Claude Code and Codex, and for people.</b></p>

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

![A requirement becomes a layout, is checked, and is judged by a separate test bench](https://raw.githubusercontent.com/scitex-ai/scitex-eda/main/docs/flow.png)

---

## Problem and Solution

| # | Problem | Solution |
|---|---------|----------|
| 1 | **Targets move** while a design is being tuned. | **Frozen requirement**: its SHA-256 stands in every result. |
| 2 | **The designer is also the judge.** | **Separate test bench**: it shares no code with the design and sees only the extracted netlist. |
| 3 | **A checker that finds nothing** may be a checker that did not run. | **Planted faults**: every run draws four errors on purpose and fails if one is not found. |
| 4 | **"It passed"** hides the conditions. | **Conditions and corners** are printed with every verdict. |

## Results

Every number comes from the layout after extraction. It is simulation, not silicon.

<!-- results:start (scripts/results_table.py) -->
<!-- results:end -->

The first group is sized for the standard condition only and misses its slow
corner. The second group has the corners as targets.

## Quick Start

```bash
scitex-eda toolchain check
scitex-eda requirements freeze examples/vco_250MHz.yaml -o vco.lock.json
scitex-eda flow execute vco.lock.json --run-dir runs/vco --jobs 4
scitex-eda result show runs/vco
```

For another frequency, change `f_mhz` in a copy of the file and run again. More
requirements are in [`examples/`](https://github.com/scitex-ai/scitex-eda/tree/main/examples).

## Installation

```bash
uv pip install scitex-eda
```

Magic, KLayout, netgen, ngspice and the SKY130 PDK are installed separately:
[which versions, and from where](https://github.com/scitex-ai/scitex-eda/blob/main/src/scitex_eda/_skills/scitex-eda/01_installation.md).

## Architecture

```mermaid
flowchart LR
    R["Requirement"] --> S["Sizing"] --> L["Layout"] --> C["DRC, LVS, planted faults"] --> X["Extraction"] --> B["Test bench"]
    B -->|target missed| S
    P["PDK"] --> S & L & C & X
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
