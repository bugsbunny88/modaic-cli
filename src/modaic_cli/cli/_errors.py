"""Exit codes and error handler decorator."""

from __future__ import annotations

import functools
import sys
import traceback
from typing import TYPE_CHECKING
from typing import Any

import click

from modaic_cli.cli._output import emit_error


if TYPE_CHECKING:
    from collections.abc import Callable


# Exit codes
EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2
EXIT_AUTH = 3
EXIT_NOT_FOUND = 4
EXIT_NETWORK = 5
EXIT_KEYBOARD_INTERRUPT = 130


def _resolve_json_flag(kwargs: dict[str, Any]) -> bool:
    """Resolve the JSON output flag from kwargs or Click context.

    Returns:
        Whether JSON output is enabled.
    """
    json_val = kwargs.get('json_out')
    if json_val is not None:
        return bool(json_val)
    ctx = click.get_current_context(silent=True)
    return bool(ctx and getattr(ctx.obj, 'json_out', False))


def _exit_for_error(error: Exception, use_json: bool) -> SystemExit:
    """Emit a structured error message and return a ``SystemExit``.

    Known exception types are mapped to specific exit codes;
    everything else exits with ``EXIT_ERROR``.

    Returns:
        A ``SystemExit`` with the appropriate exit code.
    """
    exc_exit_map = {
        FileNotFoundError: EXIT_NOT_FOUND,
        PermissionError: EXIT_AUTH,
        ConnectionError: EXIT_NETWORK,
    }
    exit_code = exc_exit_map.get(type(error), EXIT_ERROR)
    emit_error(str(error), use_json=use_json)
    if exit_code == EXIT_ERROR and not use_json:
        traceback.print_exc(file=sys.stderr)
    return SystemExit(exit_code)


def _safe_call(
    func: Callable,
    use_json: bool,
    *args: Any,  # noqa: ANN401 - generic wrapper
    **kwargs: Any,  # noqa: ANN401 - generic wrapper
) -> Any:  # noqa: ANN401 - generic wrapper
    """Call *func* and translate exceptions into ``SystemExit``.

    Returns:
        The return value of *func*.

    Raises:
        SystemExit: On ``KeyboardInterrupt`` or unhandled exception.
        _exit_for_error: Wrapped ``SystemExit`` for application errors.
    """
    try:
        return func(*args, **kwargs)
    except KeyboardInterrupt:
        raise SystemExit(EXIT_KEYBOARD_INTERRUPT) from None
    except SystemExit:
        raise
    except Exception as err:
        raise _exit_for_error(err, use_json) from err


def handle_errors() -> Callable:
    """Catch exceptions and emit structured errors.

    Returns:
        Decorator function.
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:  # noqa: ANN401 - generic wrapper
            use_json = _resolve_json_flag(kwargs)
            return _safe_call(func, use_json, *args, **kwargs)

        return wrapper

    return decorator
