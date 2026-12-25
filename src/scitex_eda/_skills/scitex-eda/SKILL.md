---
name: scitex-eda
description: |
  [WHAT] From a frozen requirement to a checked analog layout with open-source EDA tools on SKY130: sizing (ngspice), layout (Magic), DRC (Magic and KLayout), LVS (netgen), R and C extraction, independent test bench, verdict with conditions and corners.
  [WHEN] Use when the user asks to "design a ring oscillator / transmit driver / slicer / charge pump", "size this circuit", "generate the layout", "run DRC and LVS", "simulate after layout", "check the slow corner", or to change a requirement and regenerate a layout.
  [HOW] `scitex-eda requirements freeze FILE`, `scitex-eda flow execute LOCK --run-dir DIR`, `scitex-eda result show DIR`.
tags: [scitex-eda]
primary_interface: cli
interfaces:
  python: 2
  cli: 3
  mcp: 0
  skills: 3
  http: 0
---

# scitex-eda

Follow [10_operating-procedure.md](10_operating-procedure.md) step by step. It
says what you may change and what you must never change.

## Sub-skills

### Core (01–09)
- [01_installation.md](01_installation.md) — package, programs, PDK
- [02_quick-start.md](02_quick-start.md) — one oscillator, four commands
- [03_python-api.md](03_python-api.md) — the same from Python
- [04_cli-reference.md](04_cli-reference.md) — commands and exit codes

### Workflows (10–19)
- [10_operating-procedure.md](10_operating-procedure.md) — the procedure for agents and people
- [11_claude-code.md](11_claude-code.md) — with Claude Code
- [12_codex.md](12_codex.md) — with Codex
- [13_extending.md](13_extending.md) — another circuit, another PDK

### Meta (20+)
- [20_env-vars.md](20_env-vars.md) — where the programs are
- [30_limitations.md](30_limitations.md) — read before quoting a number
