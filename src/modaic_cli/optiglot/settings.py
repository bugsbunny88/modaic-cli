"""Global configuration settings for the optiglot framework."""

from __future__ import annotations

import os
from dataclasses import dataclass
from dataclasses import field
from typing import Any


@dataclass
class Settings:
    """Global settings for your run.

    Attributes:
        host_url: The URL of the server to connect to.
        dspy_module: The DSPy module to use for the run if you want to
            compile a DSPy program. Leave empty if not using DSPy.
    """

    host_url: str = os.getenv('HOST_URL', 'http://localhost:8000')
    dspy_module: Any | None = field(default=None)


settings = Settings()


def configure(host_url: str | None = None, dspy_module: object | None = None) -> None:
    """Update global settings with the provided values."""
    if host_url is not None:
        settings.host_url = host_url
    if dspy_module is not None:
        settings.dspy_module = dspy_module


def start() -> None:
    """Start the optiglot runtime (no-op placeholder)."""
