"""The exit status of a program counts, whatever it has written."""

from contextlib import suppress

import pytest

from scitex_eda._tools._run import ProgramError, run


def _program(folder, script):
    f = folder / "tool"
    f.write_text("#!/bin/sh\n" + script)
    f.chmod(0o755)
    return f


def test_text_of_a_good_run_is_returned_and_kept(tmp_path):
    # Arrange
    tool = _program(tmp_path, "echo done\n")
    # Act
    text = run([tool], tmp_path, "a.log")
    # Assert
    assert (text, (tmp_path / "a.log").read_text()) == ("done\n", "done\n")


@pytest.mark.parametrize("end, words", [("exit 3", "exit status 3"), ("kill -9 $$", "signal 9")])
def test_a_bad_end_is_an_error(tmp_path, end, words):
    # Arrange
    tool = _program(tmp_path, f"echo done\n{end}\n")
    # Act
    # Assert
    with pytest.raises(ProgramError, match=words):
        run([tool], tmp_path, "a.log")


def test_the_log_of_a_bad_end_is_kept(tmp_path):
    # Arrange
    tool = _program(tmp_path, "echo reason\nexit 1\n")
    # Act
    with suppress(ProgramError):
        run([tool], tmp_path, "a.log")
    # Assert
    assert (tmp_path / "a.log").read_text() == "reason\n"
