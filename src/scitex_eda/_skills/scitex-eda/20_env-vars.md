---
description: |
  [TOPIC] Environment variables
  [DETAILS] Locations of the PDK and the four programs.
tags: [scitex-eda-env-vars]
---

# Environment variables

| Variable | Meaning | When unset |
|---|---|---|
| `SCITEX_EDA_PDK_ROOT` | folder that contains `sky130A` | error |
| `SCITEX_EDA_MAGIC` | Magic program | `magic` on the `PATH`, else error |
| `SCITEX_EDA_KLAYOUT` | KLayout program | `klayout` on the `PATH`, else error |
| `SCITEX_EDA_NETGEN` | netgen program | `netgen` on the `PATH`, else error |
| `SCITEX_EDA_NGSPICE` | ngspice program | `ngspice` on the `PATH`, else error |
