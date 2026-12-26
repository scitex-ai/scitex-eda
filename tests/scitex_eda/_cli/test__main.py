import json

import pytest
from click.testing import CliRunner

from scitex_eda import __all__ as API
from scitex_eda._cli import main

TOOLS = ("MAGIC", "KLAYOUT", "NETGEN", "NGSPICE", "PDK_ROOT")


def _run(*args, **env):
    return CliRunner().invoke(main, [str(a) for a in args], env=env)


def test_toolchain_check_without_programs_exits_1_and_names_all():
    # Arrange
    env = dict({f"SCITEX_EDA_{k}": None for k in TOOLS}, PATH="")
    # Act
    r = _run("toolchain", "check", **env)
    # Assert
    assert r.exit_code == 1 and all(f"SCITEX_EDA_{k}" in r.output for k in TOOLS)


def test_flow_execute_refuses_an_unfrozen_file(examples, tmp_path):
    # Arrange
    plain = tmp_path / "plain.json"
    plain.write_text("{}")
    # Act
    r = _run("flow", "execute", plain, "--run-dir", tmp_path / "run")
    # Assert
    assert r.exit_code == 1 and "not frozen" in r.output


def test_flow_execute_refuses_a_used_folder(examples, tmp_path):
    # Arrange
    lock = tmp_path / "v.lock.json"
    _run("requirements", "freeze", examples / "vco_250MHz.yaml", "-o", lock)
    # Act
    r = _run("flow", "execute", lock, "--run-dir", tmp_path)
    # Assert
    assert r.exit_code == 1 and "is not empty" in r.output


def test_validate_names_the_problem(tmp_path):
    # Arrange
    f = tmp_path / "bad.yaml"
    f.write_text("name: x\n")
    # Act
    r = _run("requirements", "validate", f)
    # Assert
    assert r.exit_code == 1 and "missing 'targets'" in r.output


def test_list_python_apis_matches_the_package():
    # Arrange
    # Act
    r = _run("list-python-apis", "--json")
    # Assert
    assert [x["name"] for x in json.loads(r.output)] == [n for n in API if n != "__version__"]


def test_skills_get_refuses_a_path_outside():
    # Arrange
    # Act
    r = _run("skills", "get", "../../__init__.py")
    # Assert
    assert r.exit_code == 1


def test_skills_get_accepts_a_name_without_the_ending():
    # Arrange
    full = _run("skills", "get", "SKILL.md")
    # Act
    r = _run("skills", "get", "SKILL")
    # Assert
    assert r.exit_code == 0 and r.output == full.output


@pytest.mark.parametrize("args", [("circuit", "show", "nope"), ("pdk", "show", "nope")])
def test_unknown_names_give_a_clear_line(args):
    # Arrange
    # Act
    r = _run(*args)
    # Assert
    assert r.exit_code == 1 and "unknown" in r.output


def test_skills_install_refuses_to_overwrite_without_yes(tmp_path):
    # Arrange
    _run("skills", "install", tmp_path)
    # Act
    codes = [_run("skills", "install", tmp_path, *a).exit_code for a in ((), ("--yes",))]
    # Assert
    assert codes == [1, 0]


def test_shell_completion_is_written_once(tmp_path):
    # Arrange
    env = dict(HOME=str(tmp_path))
    # Act
    for _ in range(2):
        _run("install-shell-completion", "--shell", "zsh", "--yes", **env)
    # Assert
    assert (tmp_path / ".zshrc").read_text().count("#compdef scitex-eda") == 1


def test_json_before_the_command_gives_json():
    # Arrange
    # Act
    r = _run("--json", "circuit", "list")
    # Assert
    assert "ring_vco" in json.loads(r.output)
