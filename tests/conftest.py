"""Shared fixtures for modaic-cli tests."""

import pytest


@pytest.fixture
def cli_runner():
    """Create a Typer CLI test runner."""
    from typer.testing import CliRunner

    return CliRunner()


@pytest.fixture
def app():
    """Get the root Typer app."""
    from modaic_cli.cli._app import app

    return app
