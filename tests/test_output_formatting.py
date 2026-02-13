"""Test JSON output formatting and error handling."""

import json
import sys
from io import StringIO


def test_emit_json_dict():
    from modaic_cli.cli._output import emit

    captured = StringIO()
    old_stdout = sys.stdout
    sys.stdout = captured
    try:
        emit({'key': 'value', 'num': 42}, use_json=True)
    finally:
        sys.stdout = old_stdout

    output = captured.getvalue()
    parsed = json.loads(output)
    assert parsed['key'] == 'value'
    assert parsed['num'] == 42


def test_emit_json_string():
    from modaic_cli.cli._output import emit

    captured = StringIO()
    old_stdout = sys.stdout
    sys.stdout = captured
    try:
        emit('hello world', use_json=True)
    finally:
        sys.stdout = old_stdout

    output = captured.getvalue()
    parsed = json.loads(output)
    assert parsed['message'] == 'hello world'


def test_emit_human_dict():
    from modaic_cli.cli._output import emit

    captured = StringIO()
    old_stdout = sys.stdout
    sys.stdout = captured
    try:
        emit({'status': 'ok'}, use_json=False)
    finally:
        sys.stdout = old_stdout

    output = captured.getvalue()
    assert 'status' in output
    assert 'ok' in output


def test_emit_error_json():
    from modaic_cli.cli._output import emit_error

    captured = StringIO()
    old_stderr = sys.stderr
    sys.stderr = captured
    try:
        emit_error('something failed', use_json=True)
    finally:
        sys.stderr = old_stderr

    output = captured.getvalue()
    parsed = json.loads(output)
    assert parsed['error'] == 'something failed'


def test_emit_error_human():
    from modaic_cli.cli._output import emit_error

    captured = StringIO()
    old_stderr = sys.stderr
    sys.stderr = captured
    try:
        emit_error('something failed', use_json=False)
    finally:
        sys.stderr = old_stderr

    output = captured.getvalue()
    assert 'Error:' in output
    assert 'something failed' in output


def test_exit_codes():
    from modaic_cli.cli._errors import EXIT_AUTH
    from modaic_cli.cli._errors import EXIT_ERROR
    from modaic_cli.cli._errors import EXIT_NETWORK
    from modaic_cli.cli._errors import EXIT_NOT_FOUND
    from modaic_cli.cli._errors import EXIT_OK
    from modaic_cli.cli._errors import EXIT_USAGE

    assert EXIT_OK == 0
    assert EXIT_ERROR == 1
    assert EXIT_USAGE == 2
    assert EXIT_AUTH == 3
    assert EXIT_NOT_FOUND == 4
    assert EXIT_NETWORK == 5


def test_handle_errors_resolves_json_from_kwarg():
    from modaic_cli.cli._errors import _resolve_json_flag

    assert _resolve_json_flag({'json_out': True}) is True
    assert _resolve_json_flag({'json_out': False}) is False
    assert _resolve_json_flag({}) is False


def test_handle_errors_resolves_json_from_context():
    from dataclasses import dataclass

    import click

    from modaic_cli.cli._errors import _resolve_json_flag

    @dataclass
    class _FakeCtx:
        json_out: bool = False

    ctx = click.Context(click.Command('test'), obj=_FakeCtx(json_out=True))
    with ctx:
        assert _resolve_json_flag({}) is True


def test_resolve_json_explicit_false_wins_over_context():
    from dataclasses import dataclass

    import click

    from modaic_cli.cli._errors import _resolve_json_flag

    @dataclass
    class _FakeCtx:
        json_out: bool = False

    ctx = click.Context(click.Command('test'), obj=_FakeCtx(json_out=True))
    with ctx:
        assert _resolve_json_flag({'json_out': False}) is False
