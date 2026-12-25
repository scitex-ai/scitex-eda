"""scitex-eda CLI (noun, then verb). Thin wrappers over the Python API."""

from __future__ import annotations

import inspect
import json
import shutil
from pathlib import Path

import click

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


def _echo(data):
    click.echo(json.dumps(data, indent=2, ensure_ascii=False))


@click.group(cls=Group, context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(eda.__version__, "-V", "--version", prog_name="scitex-eda")
def cli():
    """From a frozen requirement to a checked analog layout, with open-source tools.

    \b
    Examples:
      scitex-eda toolchain check
      scitex-eda requirements freeze vco.yaml -o vco.lock.json
      scitex-eda flow run vco.lock.json --run-dir runs/vco-1
      scitex-eda result show runs/vco-1
    """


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
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
def toolchain_check(pdk, as_json):
    """Find the programs, read their versions, load the PDK. Exit 1 if a flow could not be trusted.

    \b
    Example:
      scitex-eda toolchain check --json
    """
    r = eda.check_toolchain(pdk)
    if as_json:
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


@flow.command("run")
@click.argument("lock", type=FILE)
@click.option(
    "--run-dir", required=True, type=click.Path(file_okay=False), help="New or empty folder."
)
@click.option("--jobs", default=2, show_default=True, help="Simulations at the same time.")
def flow_run(lock, run_dir, jobs):
    """Size, draw, check, extract and measure until the targets are met or the rounds are used up.

    Exit 0 only for the verdict "pass". Progress goes to stderr and RUN_DIR/run.log.

    \b
    Example:
      scitex-eda flow run vco.lock.json --run-dir runs/vco-1 --jobs 4
    """
    r = eda.run_flow(lock, run_dir, jobs=jobs)
    click.echo(str(r))
    raise SystemExit(0 if r.ok else 1)


@cli.group()
def fault():
    """Planted faults."""


@fault.command("run")
@click.argument("lock", type=FILE)
@click.option(
    "--run-dir", required=True, type=click.Path(file_okay=False), help="New or empty folder."
)
def fault_run(lock, run_dir):
    """Test the checkers: a thin wire, an open, a short and a wrong width must all be found.

    \b
    Example:
      scitex-eda fault run vco.lock.json --run-dir runs/faults-1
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
def result_show(run_dirs, fmt):
    """Show verdicts together with their conditions and corners.

    \b
    Example:
      scitex-eda result show runs/vco-1 runs/vco-2 --format markdown
    """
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
def circuit_list():
    """List the circuit types.

    \b
    Example:
      scitex-eda circuit list
    """
    click.echo("\n".join(eda.list_circuits()))


@circuit.command("show")
@click.argument("name")
def circuit_show(name):
    """Show the keys a requirements file needs for one circuit type.

    \b
    Example:
      scitex-eda circuit show ring_vco
    """
    c = get_circuit(name)
    _echo(dict(name=c.name, targets=c.targets, conditions=c.conditions, start=c.start))


@cli.group()
def pdk():
    """Process design kits."""


@pdk.command("list")
def pdk_list():
    """List the supported PDKs.

    \b
    Example:
      scitex-eda pdk list
    """
    click.echo("\n".join(eda.list_pdks()))


@pdk.command("show")
@click.argument("name")
def pdk_show(name):
    """Show what the flow knows about one PDK.

    \b
    Example:
      scitex-eda pdk show sky130A
    """
    k = get_pdk(name)
    _echo(
        dict(
            name=k.name,
            min_magic=".".join(map(str, k.min_magic)),
            corners=k.corners,
            layouts=sorted(k.layouts),
            files=[k.magicrc_path, k.netgen_setup_path, k.klayout_deck_path, k.model_lib_path],
        )
    )


@cli.command("list-python-apis")
@click.option("-v", "--verbose", count=True, help="-v signatures, -vv + one-line doc.")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
def list_python_apis(verbose, as_json):
    """List the public Python API.

    \b
    Example:
      scitex-eda list-python-apis -vv
    """
    items = []
    for name in eda.__all__:
        obj = getattr(eda, name)
        doc = (inspect.getdoc(obj) or "").strip().split("\n")[0]
        items.append(dict(name=name, signature=str(inspect.signature(obj)), doc=doc))
    if as_json:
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
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
def skills_list(as_json):
    """List the bundled pages.

    \b
    Example:
      scitex-eda skills list
    """
    names = sorted(p.name for p in SKILLS_DIR.glob("*.md"))
    click.echo(json.dumps(names) if as_json else "\n".join(names))


@skills.command("get")
@click.argument("name")
def skills_get(name):
    """Print one page.

    \b
    Example:
      scitex-eda skills get SKILL.md
    """
    p = (SKILLS_DIR / name).resolve()
    if p.parent != SKILLS_DIR.resolve() or not p.is_file():
        raise click.ClickException(f"no such skill page: {name}")
    click.echo(p.read_text(encoding="utf-8"))


@skills.command("install")
@click.argument("folder", type=click.Path(file_okay=False))
@click.option("--dry-run", is_flag=True, help="Print what would be copied.")
def skills_install(folder, dry_run):
    """Copy the pages to FOLDER/scitex-eda, for example an agent's skills folder.

    \b
    Example:
      scitex-eda skills install ~/.claude/skills
    """
    target = Path(folder).expanduser() / "scitex-eda"
    if dry_run:
        click.echo(f"would copy {len(list(SKILLS_DIR.glob('*.md')))} pages to {target}")
        return
    shutil.copytree(SKILLS_DIR, target, dirs_exist_ok=True)
    click.echo(str(target))
