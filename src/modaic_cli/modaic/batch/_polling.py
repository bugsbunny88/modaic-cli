"""Configuration for batch polling behavior."""

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BatchPollingConfig:
    """Configuration for batch job polling behavior.

    Args:
        poll_interval: Seconds between status checks.
        max_poll_time: Maximum wait time (e.g. '30s', '5m', '24h').
        status_callback: Optional callback for status updates.
    """

    poll_interval: float = 30.0
    max_poll_time: str = '24h'
    status_callback: Callable | None = None
