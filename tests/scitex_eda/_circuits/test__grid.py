from types import SimpleNamespace

from scitex_eda._circuits._grid import size_on_grid


def _context(said):
    """Two sizes, one condition, and a log that is a list."""
    return SimpleNamespace(
        jobs=1,
        judged=[],
        point=dict(corner="tt"),
        netlist=lambda p, wire: "",
        build=lambda p: dict(devs=[dict(w=p["w"], l=1, nf=1)]),
        log=lambda *parts: said.append(" ".join(map(str, parts))),
    )


def _second_has_no_output(ctx, d, tag, net, point):
    if tag == "q1":
        raise RuntimeError("no simulation output, see q1.log")
    return dict(delay_ps=100)


def _run(tmp_path, quick):
    said = []
    size_on_grid(
        _context(said), tmp_path, {}, lambda ctx, guard: [dict(w=1), dict(w=2)], quick,
        lambda ctx, q, p, guard, at_corner: True,
    )  # fmt: skip
    return said


def test_log_counts_the_sizes_without_a_simulation(tmp_path):
    # Arrange
    # Act
    said = _run(tmp_path, _second_has_no_output)
    # Assert
    assert said[-1].startswith("  sizing: 1 of 2 sizes could not be simulated, first: no sim")


def test_log_is_silent_when_every_size_was_simulated(tmp_path):
    # Arrange
    # Act
    said = _run(tmp_path, lambda ctx, d, tag, net, point: dict(delay_ps=100))
    # Assert
    assert not any("could not be simulated" in line for line in said)


def test_log_counts_a_size_lost_at_a_judged_corner(tmp_path):
    # Arrange
    said = []
    ctx = _context(said)
    ctx.judged = [dict(name="slow", corner="ss")]

    def quick(ctx, d, tag, net, point):
        if tag == "c1_slow":
            raise RuntimeError("the simulation broke off")
        return dict(delay_ps=100)

    # Act
    size_on_grid(
        ctx, tmp_path, {}, lambda ctx, guard: [dict(w=1), dict(w=2)], quick,
        lambda ctx, q, p, guard, at_corner: True,
    )  # fmt: skip
    # Assert
    assert "1 of 2 sizes could not be simulated, first: corner slow" in said[-1]
