"""JSON/human output helpers for the CLI."""

from __future__ import annotations

import json
import sys
from typing import Any


def emit(payload: object, *, use_json: bool = False) -> None:
    """Emit output to stdout.

    Args:
        payload: Content to emit. If use_json is True, serialized as JSON.
                 Otherwise printed as human-readable text.
        use_json: Whether to emit as JSON.
    """
    if use_json:
        _emit_json(payload)
    elif isinstance(payload, dict):
        _emit_dict(payload)
    elif isinstance(payload, list):
        _emit_list(payload)
    else:
        typer_echo(str(payload))


def _emit_json(payload: object) -> None:
    """Serialize payload as JSON to stdout."""
    if isinstance(payload, str):
        payload = {'message': payload}
    json.dump(payload, sys.stdout, indent=2, default=str)
    sys.stdout.write('\n')


def _emit_dict(mapping: dict[str, Any]) -> None:
    """Print each key-value pair to stdout."""
    for key, field_content in mapping.items():
        typer_echo(f'{key}: {field_content}')


def _emit_list(entries: list[Any]) -> None:
    """Print each entry to stdout."""
    for entry in entries:
        typer_echo(str(entry))


def emit_error(message: str, *, use_json: bool = False) -> None:
    """Emit an error to stderr.

    Args:
        message: Error message.
        use_json: Whether to emit as JSON.
    """
    if use_json:
        json.dump({'error': message}, sys.stderr, indent=2)
        sys.stderr.write('\n')
    else:
        sys.stderr.write(f'Error: {message}\n')


def typer_echo(msg: str) -> None:
    """Print to stdout."""
    sys.stdout.write(f'{msg}\n')
