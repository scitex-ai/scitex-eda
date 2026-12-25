"""No path of a private machine may stand in a shipped file.

Maintainers can name a file with further words, one per line, in SCITEX_EDA_PRIVATE_WORDS.
"""

import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDERS = ("src", "tests", "examples", "docs", "scripts", ".github")
BINARY = {".png", ".gds", ".pyc"}
# Split so that this file does not match itself.
WORDS = ["/home/" + "[a-z]", "/scr" + "atch/", "/Us" + "ers/[a-z]"]


def _words():
    extra = os.environ.get("SCITEX_EDA_PRIVATE_WORDS")
    return WORDS + (Path(extra).read_text().split() if extra else [])


def test_no_private_word_in_any_shipped_file():
    # Arrange
    pattern = re.compile("|".join(_words()), re.I)
    files = [f for d in FOLDERS for f in (ROOT / d).rglob("*") if f.is_file()]
    files += [f for f in ROOT.iterdir() if f.is_file() and f.name != ".git"]
    # Act
    hits = [
        f"{f.relative_to(ROOT)}: {m[0]}"
        for f in files
        if f.suffix not in BINARY
        for m in [pattern.search(f.read_text(encoding="utf-8", errors="replace"))]
        if m
    ]
    # Assert
    assert hits == []
