---
description: |
  [TOPIC] Quick start
  [DETAILS] A 250 MHz oscillator from requirement to checked layout in four commands.
tags: [scitex-eda-quick-start]
---

# Quick start

`vco.yaml`:

```yaml
schema: scitex-eda/requirements/v1
name: vco_250MHz
circuit: ring_vco
pdk: sky130A
targets:
  f_mhz: 250
  f_tol: 0.03
conditions:            # the standard condition; printed with every verdict
  vctl_v: 0.9
  load_ff: 5
  corner: tt
  temp_c: 27
  vdd_v: 1.8
corners:               # judge: target | tuning_range | report
  - {name: slow, corner: ss, temp_c: 100, vdd_v: 1.62, judge: tuning_range}
  - {name: fast, corner: ff, temp_c: -40, vdd_v: 1.98, judge: tuning_range}
```

```bash
scitex-eda toolchain check
scitex-eda requirements freeze vco.yaml -o vco.lock.json
scitex-eda flow execute vco.lock.json --run-dir runs/vco-1 --jobs 4
scitex-eda result show runs/vco-1
```

**`judge`** says how a corner counts for the verdict:

| `judge` | The corner passes when |
|---|---|
| `target` | every target is met there too |
| `tuning_range` | the target frequency lies inside the tuning range (oscillators only); the frequency at the standard control voltage is shown, not judged |
| `report` | always; values are shown, and a miss is marked |

Two more tables are optional. `start:` sets the sizes the search begins with; `circuit
show NAME` prints their keys and defaults. `search: {max_rounds: 8}` changes the number
of rounds (default 5).

The charge pump has three optional targets. `startup_us` and `pulse_charge_max` are judged at
the standard condition and at every corner with `judge: target`. `mismatch_yield_min` is judged
at the standard condition only, and its corner must be `tt`: the models of random differences
exist for the typical process. Without a target `result show` prints "not checked".

| Optional target | Meaning |
|---|---|
| `startup_us: 5` | supply and reference rise from zero in six ways; both currents must be within 20 % of their target at most 5 µs after the last ramp has ended |
| `pulse_charge_max: 0.1` | UP and DOWN pulse together for `pulse_ns`; at most 10 % of the charge of one pulse may be left, at 0.9 V and at both ends of the output range |
| `mismatch_yield_min: 0.9` | at least 90 % of the randomly varied copies (40, or `search: {mismatch_runs: N}` with N from 20) stay within `mismatch_max` over the output range; the size of the current is not judged there |

The layout is `runs/vco-1/round<N>/ring_vco.gds`. For another frequency, write a
new file with a new name and run again. Nothing is drawn by hand.
