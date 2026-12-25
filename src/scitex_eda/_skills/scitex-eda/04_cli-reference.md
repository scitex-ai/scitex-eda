---
description: |
  [TOPIC] CLI reference
  [DETAILS] Commands and their exit codes.
tags: [scitex-eda-cli-reference]
---

# CLI reference

| Command | Exit 0 means |
|---|---|
| `toolchain check [--json]` | all programs and the PDK are usable |
| `requirements validate FILE` | the file is complete, no unknown key |
| `requirements freeze FILE [-o LOCK]` | the lock file with its SHA-256 is written |
| `flow execute LOCK --run-dir DIR [--jobs N]` | verdict **pass** |
| `fault plant LOCK --run-dir DIR` | every planted fault was found |
| `pex compare WITH_R WITHOUT_R` | the two extractions agree within 5 % |
| `result show DIR... [--format text\|markdown\|json]` | the results could be read |
| `result verify DIR` | the tool reports and the stored result agree |
| `circuit list [--json]`, `circuit show NAME` | keys a requirements file needs |
| `pdk list`, `pdk show NAME` | corners and files of a PDK |
| `skills list`, `skills get PAGE`, `skills install FOLDER` | these pages |
