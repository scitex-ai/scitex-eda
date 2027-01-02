from types import SimpleNamespace

from scitex_eda._flow import _run_round


def _nothing_fits(ctx, d, guard):
    """A sizing step that finds no size and leaves one log, as a real one does."""
    (d / "sim").mkdir(parents=True)
    (d / "sim" / "q0.log").write_text("Timestep too small")
    return None, guard, [dict(ok=False, why="no simulation output")]


def test_logs_are_kept_when_no_size_fits(tmp_path):
    # Arrange
    ctx = SimpleNamespace(circuit=SimpleNamespace(size=_nothing_fits))
    # Act
    _run_round(ctx, tmp_path / "round1", {}, 0.03)
    # Assert
    assert (tmp_path / "round1/sizing/sim/q0.log").read_text() == "Timestep too small"
