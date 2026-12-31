"""scitex-eda CLI (noun, then verb). Thin wrappers over the Python API."""

from __future__ import annotations

import inspect
import json
import shutil
from pathlib import Path

import click
import yaml
from click.shell_completion import get_completion_class

import scitex_eda as eda
from scitex_eda._circuits import get_circuit
from scitex_eda._pdk import get_pdk
from scitex_eda._requirements import RequirementsError
from scitex_eda._result import ResultError
from scitex_eda._tools._config import ToolchainError

SKILLS_DIR = Path(eda.__file__).parent / "_skills" / "scitex-eda"
KNOWN = (
    RequirementsError,
    ResultError,
    ToolchainError,
    FileExistsError,
    FileNotFoundError,
    KeyError,
)
FILE = click.Path(exists=True, dir_okay=False)
RUN = click.Path(exists=True, file_okay=False)


class Group(click.Group):
    """Known errors become one clear line and exit code 1; anything else keeps its traceback."""

    def invoke(self, ctx):
        try:
            return super().invoke(ctx)
        except KNOWN as e:
            text = e.args[0] if isinstance(e, KeyError) and e.args else e
            raise click.ClickException(str(text)) from e


json_option = click.option("--json", "as_json", is_flag=True, help="Output as JSON.")


def _echo(data):
    click.echo(json.dumps(data, indent=2, ensure_ascii=False))


def _wants_json(as_json):
    """--json works at the command and before it."""
    return as_json or click.get_current_context().find_root().params.get("as_json", False)


def _show(data, text, as_json):
    _echo(data) if _wants_json(as_json) else click.echo(text)


def _print_all_help(ctx, _param, value):
    if not value:
        return

    def walk(command, parent, name):
        c = click.Context(command, info_name=name, parent=parent)
        click.echo(command.get_help(c) + "\n")
        for n, sub in sorted(getattr(command, "commands", {}).items()):
            walk(sub, c, n)

    walk(ctx.command, None, "scitex-eda")
    ctx.exit()


@click.group(
    cls=Group,
    invoke_without_command=True,
    context_settings={"help_option_names": ["-h", "--help"]},
    help=f"""scitex-eda (v{eda.__version__}) — from a frozen requirement to a checked analog layout.

    Locations of the programs and the PDK come from SCITEX_EDA_* environment variables;
    the command reads no configuration file.

    \b
    Examples:
      scitex-eda toolchain check
      scitex-eda requirements freeze vco.yaml -o vco.lock.json
      scitex-eda flow execute vco.lock.json --run-dir runs/vco-1
      scitex-eda result show runs/vco-1
    """,
)
@click.version_option(eda.__version__, "-V", "--version", prog_name="scitex-eda")
@click.option(
    "--help-recursive",
    is_flag=True,
    is_eager=True,
    expose_value=False,
    callback=_print_all_help,
    help="Show the help of every command.",
)
@json_option
@click.pass_context
def cli(ctx, as_json):
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


@cli.group()
def requirements():
    """Validate and freeze a requirements file."""


@requirements.command("validate")
@click.argument("file", type=FILE)
def requirements_validate(file):
    """Check a requirements file without running anything.

    \b
    Example:
      scitex-eda requirements validate vco.yaml
    """
    r = eda.load_requirements(file)
    click.echo(f"valid: {r.name} ({r.circuit}, {r.pdk}), sha256 {r.sha256}")


@requirements.command("freeze")
@click.argument("file", type=FILE)
@click.option("-o", "--output", default=None, help="Default: FILE with suffix .lock.json")
def requirements_freeze(file, output):
    """Write the frozen form with its SHA-256. A changed target needs a new file name.

    \b
    Example:
      scitex-eda requirements freeze vco.yaml -o vco.lock.json
    """
    r = eda.freeze_requirements(file, output)
    click.echo(f"{r.path}  sha256 {r.sha256}")


@cli.group()
def toolchain():
    """The external programs and the PDK."""


@toolchain.command("check")
@click.option("--pdk", default="sky130A", show_default=True)
@json_option
def toolchain_check(pdk, as_json):
    """Find the programs, read their versions, load the PDK. Exit 1 if a flow could not be trusted.

    \b
    Example:
      scitex-eda toolchain check --json
    """
    r = eda.check_toolchain(pdk)
    if _wants_json(as_json):
        _echo(r.to_dict())
    else:
        for k, v in r.versions.items():
            click.echo(f"{k:8s} {v}")
        for p in r.problems:
            click.echo(f"problem: {p}")
        click.echo("ok" if r.ok else "NOT usable")
    raise SystemExit(0 if r.ok else 1)


@cli.group()
def flow():
    """Design a circuit."""


@flow.command("execute")
@click.argument("lock", type=FILE)
@click.option(
    "--run-dir", required=True, type=click.Path(file_okay=False), help="New or empty folder."
)
@click.option("--jobs", default=2, show_default=True, help="Simulations at the same time.")
def flow_execute(lock, run_dir, jobs):
    """Size, draw, check, extract and measure until the targets are met or the rounds are used up.

    Exit 0 only for the verdict "pass". Progress goes to stderr and RUN_DIR/run.log.

    \b
    Example:
      scitex-eda flow execute vco.lock.json --run-dir runs/vco-1 --jobs 4
    """
    r = eda.run_flow(lock, run_dir, jobs=jobs)
    click.echo(str(r))
    raise SystemExit(0 if r.ok else 1)


@cli.group()
def fault():
    """Planted faults."""


@fault.command("plant")
@click.argument("lock", type=FILE)
@click.option(
    "--run-dir", required=True, type=click.Path(file_okay=False), help="New or empty folder."
)
def fault_plant(lock, run_dir):
    """Test the checkers: a thin wire, an open, a short, a wrong width and an
    antenna error must all be found.

    \b
    Example:
      scitex-eda fault plant vco.lock.json --run-dir runs/faults-1
    """
    r = eda.run_faults(lock, run_dir)
    _echo(r)
    raise SystemExit(0 if r["ok"] else 1)


@cli.group()
def pex():
    """Extracted netlists."""


@pex.command("compare")
@click.argument("with_r", type=FILE)
@click.argument("without_r", type=FILE)
def pex_compare(with_r, without_r):
    """Compare the total capacitance extracted with and without resistors. Exit 1 above 5 %.

    \b
    Example:
      scitex-eda pex compare vco_pex.spice vco_conly.spice
    """
    r = eda.compare_extractions(with_r, without_r)
    _echo(r)
    raise SystemExit(0 if r["ok"] else 1)


@cli.group()
def result():
    """Results of finished runs."""


@result.command("show")
@click.argument("run_dirs", type=RUN, nargs=-1, required=True)
@click.option("--format", "fmt", type=click.Choice(["text", "markdown", "json"]), default="text")
@json_option
def result_show(run_dirs, fmt, as_json):
    """Show verdicts together with their conditions and corners.

    \b
    Example:
      scitex-eda result show runs/vco-1 runs/vco-2 --format markdown
    """
    fmt = "json" if _wants_json(as_json) else fmt
    if fmt == "text":
        for d in run_dirs:
            click.echo(str(eda.load_result(d)))
    else:
        click.echo(eda.render_table(run_dirs, fmt))


@result.command("verify")
@click.argument("run_dir", type=RUN)
def result_verify(run_dir):
    """Judge again from the tools' own report files and the frozen requirements.

    \b
    Example:
      scitex-eda result verify runs/vco-1
    """
    r = eda.verify_result(run_dir)
    for p in r.problems:
        click.echo(f"problem: {p}")
    click.echo(f"{'consistent' if r.ok else 'NOT consistent'}, verdict {r.verdict}")
    raise SystemExit(0 if r.ok else 1)


@cli.group()
def circuit():
    """Circuit types."""


@circuit.command("list")
@json_option
def circuit_list(as_json):
    """List the circuit types.

    \b
    Example:
      scitex-eda circuit list
    """
    names = eda.list_circuits()
    _show(names, "\n".join(names), as_json)


@circuit.command("show")
@click.argument("name")
@json_option
def circuit_show(name, as_json):
    """Show the keys a requirements file needs for one circuit type.

    \b
    Example:
      scitex-eda circuit show ring_vco
    """
    c = get_circuit(name)
    data = dict(name=c.name, targets=c.targets, conditions=c.conditions, start=c.start)
    if c.optional_targets:
        data["optional_targets"] = c.optional_targets
    _show(data, yaml.safe_dump(data, sort_keys=False).rstrip(), as_json)


@cli.group()
def pdk():
    """Process design kits."""


@pdk.command("list")
@json_option
def pdk_list(as_json):
    """List the supported PDKs.

    \b
    Example:
      scitex-eda pdk list
    """
    names = eda.list_pdks()
    _show(names, "\n".join(names), as_json)


@pdk.command("show")
@click.argument("name")
@json_option
def pdk_show(name, as_json):
    """Show what the flow knows about one PDK.

    \b
    Example:
      scitex-eda pdk show sky130A
    """
    k = get_pdk(name)
    data = dict(
        name=k.name,
        min_magic=".".join(map(str, k.min_magic)),
        corners=list(k.corners),
        layouts=sorted(k.layouts),
        files=[k.magicrc_path, k.netgen_setup_path, k.klayout_deck_path, k.model_lib_path],
    )
    _show(data, yaml.safe_dump(data, sort_keys=False).rstrip(), as_json)


@cli.command("list-python-apis")
@click.option("-v", "--verbose", count=True, help="-v signatures, -vv + one-line doc.")
@json_option
def list_python_apis(verbose, as_json):
    """List the public Python API.

    \b
    Example:
      scitex-eda list-python-apis -vv
    """
    items = []
    for name in eda.__all__:
        obj = getattr(eda, name)
        if not callable(obj):
            continue
        doc = (inspect.getdoc(obj) or "").strip().split("\n")[0]
        items.append(dict(name=name, signature=str(inspect.signature(obj)), doc=doc))
    if _wants_json(as_json):
        _echo(items)
        return
    for it in items:
        click.echo(it["name"] + (it["signature"] if verbose >= 1 else ""))
        if verbose >= 2:
            click.echo(f"    {it['doc']}")


@cli.group()
def skills():
    """Operating procedure for AI agents (Claude Code, Codex) and people."""


@skills.command("list")
@json_option
def skills_list(as_json):
    """List the bundled pages.

    \b
    Example:
      scitex-eda skills list
    """
    names = sorted(p.name for p in SKILLS_DIR.glob("*.md"))
    _show(names, "\n".join(names), as_json)


@skills.command("get")
@click.argument("name")
@json_option
def skills_get(name, as_json):
    """Print one page. The ending .md may be left out.

    \b
    Example:
      scitex-eda skills get SKILL
    """
    if not name.endswith(".md"):
        name += ".md"
    p = (SKILLS_DIR / name).resolve()
    if p.parent != SKILLS_DIR.resolve() or not p.is_file():
        raise click.ClickException(f"no such skill page: {name} (see: scitex-eda skills list)")
    text = p.read_text(encoding="utf-8")
    _show(dict(name=name, text=text), text, as_json)


@skills.command("install")
@click.argument("folder", type=click.Path(file_okay=False))
@click.option("--dry-run", is_flag=True, help="Print what would be copied.")
@click.option("-y", "--yes", is_flag=True, help="Overwrite existing pages without asking.")
def skills_install(folder, dry_run, yes):
    """Copy the pages to FOLDER/scitex-eda, for example an agent's skills folder.

    \b
    Example:
      scitex-eda skills install ~/.claude/skills
    """
    target = Path(folder).expanduser() / "scitex-eda"
    if dry_run:
        click.echo(f"would copy {len(list(SKILLS_DIR.glob('*.md')))} pages to {target}")
        return
    if target.exists() and not yes:
        raise click.ClickException(f"{target} exists; use --yes to overwrite its pages")
    shutil.copytree(SKILLS_DIR, target, dirs_exist_ok=True)
    click.echo(str(target))


@cli.group()
def mcp():
    """Model Context Protocol."""


@mcp.command("list-tools")
@json_option
def mcp_list_tools(as_json):
    """List the MCP tools. There are none: agents use this command line.

    \b
    Example:
      scitex-eda mcp list-tools
    """
    _show([], "no MCP tools; use the command line (scitex-eda skills get SKILL.md)", as_json)


SHELLS = click.Choice(["bash", "zsh", "fish"])
RC = dict(bash="~/.bashrc", zsh="~/.zshrc", fish="~/.config/fish/completions/scitex-eda.fish")


def _completion(shell):
    return get_completion_class(shell)(cli, {}, "scitex-eda", "_SCITEX_EDA_COMPLETE").source()


@cli.command("print-shell-completion")
@click.option("--shell", type=SHELLS, default="bash", show_default=True)
def print_shell_completion(shell):
    """Print the completion script of a shell.

    \b
    Example:
      scitex-eda print-shell-completion --shell zsh
    """
    click.echo(_completion(shell))


@cli.command("install-shell-completion")
@click.option("--shell", type=SHELLS, default="bash", show_default=True)
@click.option("--dry-run", is_flag=True, help="Print what would be written.")
@click.option("-y", "--yes", is_flag=True, help="Write the file.")
def install_shell_completion(shell, dry_run, yes):
    """Add the completion script to the start file of a shell.

    \b
    Example:
      scitex-eda install-shell-completion --shell bash --yes
    """
    target, script = Path(RC[shell]).expanduser(), _completion(shell)
    if dry_run:
        click.echo(f"would add {len(script.splitlines())} lines to {target}")
        return
    if not yes:
        raise click.ClickException(f"this changes {target}; use --yes")
    old = target.read_text(encoding="utf-8") if target.exists() else ""
    if script not in old:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as f:
            f.write("\n" + script + "\n")
    click.echo(str(target))
