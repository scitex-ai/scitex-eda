---
description: |
  [TOPIC] Python API
  [DETAILS] freeze_requirements, run_flow, load_result, verify_result, render_table.
tags: [scitex-eda-python-api]
---

# Python API

```python
import scitex_eda as eda

report = eda.check_toolchain("sky130A")  # .ok, .versions, .problems
lock = eda.freeze_requirements("vco.yaml", "vco.lock.json")  # .path, .sha256
result = eda.run_flow(lock.path, "runs/vco-1", jobs=4)  # .ok, .verdict, .data
print(result)  # verdict with conditions and corners
eda.verify_result("runs/vco-1")  # judges again from the tool reports
print(eda.render_table(["runs/vco-1", "runs/vco-2"]))
```

`scitex-eda list-python-apis -vv` lists every function.
