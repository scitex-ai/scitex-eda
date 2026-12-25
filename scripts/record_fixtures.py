"""Copy the files the real programs wrote in a run folder to tests/scitex_eda/fixtures/recorded.

    python scripts/record_fixtures.py RUN_DIR tests/scitex_eda/fixtures/recorded/NAME

Only installation paths and the user name are replaced. Numbers and wording stay as written.
"""

import json
import re
import sys
from pathlib import Path

REPORTS = ("2_drc.log", "drc_magic.rpt", "drc_klayout.lyrdb", "lvs.rpt")
NETLISTS = ("sch", "lvs", "pex", "conly")
PATH = re.compile(r"(?:/[\w.+-]+){2,}/(?=[\w.+-]+)")


def neutral(text: str) -> str:
    return PATH.sub("/path/to/", text)


def copy(src: Path, dst: Path) -> None:
    if src.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        name = dst.name.replace(".log", ".log.txt")  # *.log is ignored by git
        dst.with_name(name).write_text(neutral(src.read_text(errors="replace")))


def main(run: Path, out: Path) -> None:
    result = json.loads((run / "result.json").read_text())
    cell = result["circuit"]
    last = sorted(run.glob("round*"), key=lambda p: int(p.name[5:]))[-1]
    for folder in (last, *sorted((run / "faults").iterdir())):
        target = out / folder.relative_to(run)
        for name in (*REPORTS, *(f"{cell}_{n}.spice" for n in NETLISTS)):
            copy(folder / name, target / name)
    for name in ("result.json", "requirements.lock.json"):
        copy(run / name, out / name)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
