"""modaic program [load|save|inspect|push] commands."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import click
import typer

from modaic_cli.cli._errors import handle_errors
from modaic_cli.cli._output import emit
from modaic_cli.modaic.auto._auto_classes import AutoProgram


_JSON_FLAG = '--json'
_JSON_HELP = 'Output as JSON to stdout.'


@dataclass
class _ProgramCtx:
    json_out: bool = False
    token: str | None = None


program_app = typer.Typer(
    name='program',
    help='Manage DSPy precompiled programs.',
    no_args_is_help=True,
)


@program_app.callback()
def _program_common(
    ctx: typer.Context,
    json_out: bool = typer.Option(False, _JSON_FLAG, help=_JSON_HELP),
    token: str | None = typer.Option(None, help='Modaic access token.'),
) -> None:
    """Set common options for all program subcommands."""
    ctx.obj = _ProgramCtx(json_out=json_out, token=token)


@program_app.command()
@handle_errors()
def load(
    path: str = typer.Argument(help='Local path or hub ID (user/repo).'),
    rev: str = typer.Option('main', help='Revision (branch, tag, or commit SHA).'),
) -> None:
    """Load a precompiled program from a local path or Modaic Hub."""
    cmd: _ProgramCtx = click.get_current_context().obj

    program = AutoProgram.from_precompiled(
        path,
        access_token=cmd.token,
        rev=rev,
    )

    output = {
        'status': 'loaded',
        'path': str(path),
        'rev': rev,
        'type': type(program).__name__,
    }
    if program._source_commit:  # noqa: SLF001 - internal: reading auto-load metadata for CLI output
        output['commit'] = str(program._source_commit)  # noqa: SLF001 - internal: reading auto-load metadata for CLI output

    emit(output, use_json=cmd.json_out)


@program_app.command()
@handle_errors()
def save(
    path: str = typer.Argument(help='Local directory to save program to.'),
) -> None:
    """Save the current program to a local directory."""
    cmd: _ProgramCtx = click.get_current_context().obj
    save_dir = Path(path)
    save_dir.mkdir(parents=True, exist_ok=True)

    output = {
        'status': 'saved',
        'path': str(save_dir.resolve()),
        'message': (
            'Use the Python API to save a loaded program: '
            'program.save_precompiled(path)'
        ),
    }

    emit(output, use_json=cmd.json_out)


def _resolve_program_dir(
    path: str,
    token: str | None,
    rev: str,
) -> Path:
    """Resolve local or remote path to a local directory.

    Returns:
        The path to the local program directory.
    """
    from modaic_cli.modaic.precompiled._path_utils import is_local_path

    if is_local_path(path):
        return Path(path)
    from modaic_cli.modaic.hub._snapshot import load_repo

    program_dir, _ = load_repo(
        path,
        access_token=token,
        is_local=False,
        rev=rev,
    )
    return program_dir


def _read_json_file(program_dir: Path, filename: str) -> object | None:
    """Read and parse a JSON file if it exists.

    Returns:
        Parsed JSON content, or None if the file does not exist.
    """
    target = program_dir / filename
    if not target.exists():
        return None
    return json.loads(target.read_text(encoding='utf-8'))


def _inspect_program_state(program_dir: Path, output: dict) -> None:
    """Add program state info to the output dict."""
    program_state = _read_json_file(program_dir, 'program.json')
    if program_state is None:
        output['program'] = None
        return
    if isinstance(program_state, dict):
        output['predictors'] = list(program_state.keys())
        output['predictor_count'] = len(program_state)
    else:
        output['program_state_type'] = type(program_state).__name__


@program_app.command()
@handle_errors()
def inspect(
    path: str = typer.Argument(help='Local path or hub ID to inspect.'),
    rev: str = typer.Option('main', help='Revision.'),
) -> None:
    """Inspect a precompiled program's config and state."""
    cmd: _ProgramCtx = click.get_current_context().obj
    program_dir = _resolve_program_dir(path, cmd.token, rev)

    output: dict = {'path': str(path)}

    config = _read_json_file(program_dir, 'config.json')
    if config is not None:
        output['config'] = config
    else:
        output['config'] = None
        output['config_error'] = f'config.json not found in {path}'

    _inspect_program_state(program_dir, output)

    auto_classes = _read_json_file(program_dir, 'auto_classes.json')
    if auto_classes is not None:
        output['auto_classes'] = auto_classes

    emit(output, use_json=cmd.json_out)


@program_app.command()
@handle_errors()
def push(
    path: str = typer.Argument(help='Local path to push from.'),
    repo: str = typer.Option(..., help='Hub repo path (user/repo).'),
    message: str = typer.Option('(no commit message)', help='Commit message.'),
    private: bool = typer.Option(False, help='Make repository private.'),
    branch: str = typer.Option('main', help='Branch to push to.'),
) -> None:
    """Push a precompiled program to Modaic Hub."""
    cmd: _ProgramCtx = click.get_current_context().obj
    from modaic_cli.modaic.hub._models import PushConfig

    program = AutoProgram.from_precompiled(path)
    push_config = PushConfig(
        repo_path=repo,
        access_token=cmd.token,
        commit_message=message,
        private=private,
        branch=branch,
    )
    commit = program.push_to_hub(push_config)

    output = {
        'status': 'pushed',
        'repo': repo,
        'commit': str(commit),
        'branch': branch,
    }
    emit(output, use_json=cmd.json_out)
