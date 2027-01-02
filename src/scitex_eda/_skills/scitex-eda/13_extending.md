---
description: |
  [TOPIC] Extending
  [DETAILS] What a new circuit and a new PDK have to provide.
tags: [scitex-eda-extending]
---

# Another circuit, another PDK

**A circuit** is one `Circuit` record: the required keys, `topology`, `size`,
`learn` and `bench`. Start from `_circuits/tx_driver.py` and `_bench/tx_driver.py`
and register it with `scitex_eda.register_circuit(name, circuit)`. The bench
gets a netlist and the requirement, and imports no design code.

**A PDK** is one `Pdk` record: file locations, the oldest usable Magic, corners,
device names, and the layout generators. Register it with
`scitex_eda.register_pdk(name, pdk)`. The two layout generators of SKY130 use its
rule values and layer names, so a new process needs its own generators. The start
sizes and sizing grids of the circuits are chosen for 1.8 V SKY130 transistors and
need new values too. Flow, checks, benches and results stay as they are.

Only SKY130 (variant A) has been run.

**One analysis per deck.** A bench writes exactly one `.op`, `.dc`, `.ac` or `.tran` line with a dot,
plain and without a remark. The control part has one line `run`.
The simulator call reads from it how much data has to come. Less data, no such line, or a `.dc`
line with two sweeps is "not computed".
