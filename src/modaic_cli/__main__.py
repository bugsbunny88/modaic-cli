"""Allow running modaic_cli as a module: python -m modaic_cli."""

from modaic_cli.cli._app import app


app()
