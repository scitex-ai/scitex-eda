import ast
from pathlib import Path

import pytest

import scitex_eda._bench as bench

FILES = sorted(Path(bench.__file__).parent.glob("*.py"))
FORBIDDEN = ("_circuits", "_pdk", "_flow", "_physical")


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_bench_never_imports_design_code(path):
    # Arrange
    nodes = [
        n
        for n in ast.walk(ast.parse(path.read_text()))
        if isinstance(n, (ast.Import, ast.ImportFrom))
    ]
    # Act
    names = [f"{getattr(n, 'module', '')} {' '.join(a.name for a in n.names)}" for n in nodes]
    # Assert
    assert not [n for n in names if any(f in n for f in FORBIDDEN)]
