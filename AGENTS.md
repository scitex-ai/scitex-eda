# For AI agents

- **Using scitex-eda to design a circuit:** read
  `src/scitex_eda/_skills/scitex-eda/10_operating-procedure.md` and follow it. Never
  change a target, a limit or a report to get a pass.
- **Changing this repository:** `python -m pytest` and `ruff check src tests` must
  pass. No mocks: parsers are tested on files the real programs wrote
  (`scripts/record_fixtures.py`). A bench never imports design code.
