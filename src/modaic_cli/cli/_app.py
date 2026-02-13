"""Root Typer app with --version callback."""

from importlib.metadata import version

import typer


_VERSION = version('modaic-cli')

app = typer.Typer(
    name='modaic',
    help='Unified CLI for prompt optimization and DSPy program management.',
    no_args_is_help=True,
    add_completion=False,
)


def _version_callback(show_version: bool) -> None:
    if show_version:
        typer.echo(f'modaic-cli {_VERSION}')
        raise typer.Exit


@app.callback()
def main(
    version: bool | None = typer.Option(
        None,
        '--version',
        callback=_version_callback,
        is_eager=True,
        help='Show version and exit.',
    ),
) -> None:
    """Modaic CLI — AI-agent-friendly prompt optimization and program management."""


# --- Sub-command assembly (moved from cli/__init__.py) ---

from modaic_cli.cli.batch import batch_app  # noqa: E402
from modaic_cli.cli.hub import hub_app  # noqa: E402
from modaic_cli.cli.optimize import optimize_app  # noqa: E402
from modaic_cli.cli.program import program_app  # noqa: E402


app.add_typer(optimize_app)
app.add_typer(program_app)
app.add_typer(hub_app)
app.add_typer(batch_app)
