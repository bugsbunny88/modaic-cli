"""modaic hub [search|login] commands."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

import typer

from modaic_cli.cli._errors import handle_errors
from modaic_cli.cli._output import emit
from modaic_cli.cli._output import emit_error


_REQUEST_TIMEOUT: Final = 30
_AUTH_FILE_MODE: Final = 0o600


hub_app = typer.Typer(
    name='hub',
    help='Interact with Modaic Hub.',
    no_args_is_help=True,
)


@hub_app.command()
@handle_errors()
def search(
    query: str = typer.Argument(help='Search query.'),
    json_out: bool = typer.Option(False, '--json', help='Output as JSON to stdout.'),
) -> None:
    """Search Modaic Hub for programs."""
    import requests

    from modaic_cli.modaic.constants import MODAIC_API_URL

    url = f'{MODAIC_API_URL}/api/v2/repos/search'
    resp = requests.get(url, params={'q': query, 'limit': 20}, timeout=_REQUEST_TIMEOUT)
    resp.raise_for_status()
    body = resp.json()

    matches = body.get('data', body) if isinstance(body, dict) else body

    emit({'query': query, 'results': matches}, use_json=json_out)


@hub_app.command()
@handle_errors()
def login(
    token: str | None = typer.Option(
        None,
        help='Modaic access token. If not provided, reads from stdin.',
    ),
    json_out: bool = typer.Option(False, '--json', help='Output as JSON to stdout.'),
) -> None:
    """Store Modaic Hub authentication token.

    Raises:
        SystemExit: If no token is provided.
    """
    from platformdirs import user_config_dir

    if token is None:
        import sys

        if sys.stdin.isatty() and not json_out:
            token = typer.prompt('Enter your Modaic access token', hide_input=True)
        else:
            token = sys.stdin.readline().strip()

    if not token:
        emit_error('No token provided.', use_json=json_out)
        raise SystemExit(2)

    config_dir = Path(user_config_dir('modaic-cli', appauthor=False))
    config_dir.mkdir(parents=True, exist_ok=True)
    auth_file = config_dir / 'auth.json'

    with Path(auth_file).open('w', encoding='utf-8') as token_fp:
        json.dump({'token': token}, token_fp, indent=2)

    auth_file.chmod(_AUTH_FILE_MODE)

    emit({'status': 'logged_in', 'config': str(auth_file)}, use_json=json_out)
