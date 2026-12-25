---
description: |
  [TOPIC] Operating procedure
  [DETAILS] The steps an AI agent or a person follows, what may be changed, what must not, and how to report.
tags: [scitex-eda-operating-procedure]
---

# Operating procedure

1. **Check the tools.** `scitex-eda toolchain check`. Stop if it is not ok, and
   report the problem lines.
2. **Write the requirement.** `scitex-eda circuit show NAME` prints the keys. Ask
   the user for every target you were not given. Do not invent one.
3. **Validate and freeze.** `requirements validate`, then `requirements freeze`.
   From here on the targets are fixed. A changed target is a new file with a new
   name, and the old result stays.
4. **Run.** `flow execute LOCK --run-dir NEW_FOLDER`. It takes minutes to an hour.
   Planted faults are part of the run.
5. **Read the result.** `result show`, then `result verify`.
6. **On a miss**, read the `reason` and `run.log`, change the design, freeze
   under a new name and run again in a new folder.

| You may change | You must never change |
|---|---|
| start sizes, number of rounds | a target, a tolerance or a check limit, to get a pass |
| the circuit's topology or its sizing grid | extracted netlists, reports, `result.json` |
| the number of parallel jobs | capacitances by a factor |

**Reporting.** Quote the whole block that `result show` prints: verdict,
standard condition, every corner. Never write "passed" alone. A corner marked
`report` can be missed although the verdict is pass; say so.
