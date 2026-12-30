"""Data that is empty, cut inside a line or not a number never reaches a bench."""

import pytest

from scitex_eda._tools._ngspice import read_columns


def test_columns_are_returned(tmp_path):
    # Arrange
    f = tmp_path / "a.dat"
    f.write_text(" 0 1\n 1 2\n")
    # Act
    t, v = read_columns(f)
    # Assert
    assert (t.tolist(), v.tolist()) == ([0, 1], [1, 2])


@pytest.mark.filterwarnings("ignore:loadtxt")
@pytest.mark.parametrize("text", ["", " 0 1\n 1\n", " 0 1\n 1 nan\n", " 0 1\n 1 inf\n"])
def test_unusable_data_is_refused(tmp_path, text):
    # Arrange
    f = tmp_path / "a.dat"
    f.write_text(text)
    # Act
    # Assert
    with pytest.raises(RuntimeError, match="simulation output"):
        read_columns(f)
