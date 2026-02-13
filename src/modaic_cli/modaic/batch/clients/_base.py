"""Base batch client class and JSONL creation."""

import json
import logging
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from modaic_cli.modaic.batch.clients import _constants
from modaic_cli.modaic.batch.types import BatchRequest
from modaic_cli.modaic.batch.types import BatchResponse
from modaic_cli.modaic.batch.types import ResultItem
from modaic_cli.modaic.constants import BATCH_DIR


StatusCallback = (  # fmt: skip
    Callable[[str, str, int | None, dict], None] | None
)

logger = logging.getLogger(__name__)


def _parse_time_string(time_str: str) -> float:
    """Parse '30s', '5m', or '24h' into seconds.

    Args:
        time_str: Number followed by s, m, or h.

    Returns:
        Seconds as a float.

    Raises:
        ValueError: If format is invalid.
    """
    match = re.match(
        r'^(\d+(?:\.\d+)?)\s*([smh])$',
        time_str.strip().lower(),
    )
    if not match:
        msg = f"Invalid time format: '{time_str}'. Expected '30s', '5m', or '24h'."
        raise ValueError(msg)
    amount = float(match.group(1))
    unit = match.group(2)
    multipliers = {
        's': 1,
        'm': _constants.SECONDS_PER_MINUTE,
        'h': _constants.SECONDS_PER_HOUR,
    }
    return amount * multipliers[unit]


class BatchClient:
    """Base class for batch processing clients."""

    provider: str

    def __init__(
        self,
        api_key: str | None = None,
        poll_interval: float = 30.0,
        max_poll_time: str = _constants.DEFAULT_POLL_TIME,
        status_callback: StatusCallback = None,
    ) -> None:
        """Initialize a batch client.

        Args:
            api_key: Optional API key for the provider.
            poll_interval: Seconds between status checks.
            max_poll_time: Max wait time like '24h'.
            status_callback: Optional progress callback.
        """
        self.api_key = api_key
        self.poll_interval = poll_interval
        self.max_poll_time = max_poll_time
        self.status_callback = status_callback
        self._max_poll_time_s = _parse_time_string(max_poll_time)
        self._consecutive_failures = 0

    def format(
        self,
        batch_request: BatchRequest,
    ) -> list[dict]:
        """Format batch request into provider JSONL."""
        raise NotImplementedError

    def parse(
        self,
        raw_result: dict[str, Any],
    ) -> ResultItem:
        """Parse a raw result line into ResultItem."""
        raise NotImplementedError

    async def submit(
        self,
        batch_request: BatchRequest,
    ) -> str:
        """Submit a batch job, return batch ID."""
        raise NotImplementedError

    async def get_status(
        self,
        batch_id: str,
    ) -> tuple[str, int | None]:
        """Get (status, progress) for a batch job."""
        raise NotImplementedError

    async def get_results(self, batch_id: str) -> BatchResponse:
        """Get results of a completed batch job."""
        raise NotImplementedError

    async def cancel(self, batch_id: str) -> bool:
        """Cancel a batch job."""
        raise NotImplementedError


def create_jsonl(
    client: BatchClient,
    batch_request: BatchRequest,
    path: Path | None = None,
) -> Path:
    """Create a JSONL file from a batch request.

    Args:
        client: The batch client (for format()).
        batch_request: The request to serialize.
        path: Optional output path.

    Returns:
        Path to the created JSONL file.
    """
    if path is None:
        BATCH_DIR.mkdir(parents=True, exist_ok=True)
        path = BATCH_DIR / f'batch_{id(batch_request)}.jsonl'
    formatted = client.format(batch_request)
    with Path(path).open(
        'w',
        encoding=_constants.ENCODING_UTF8,
    ) as fh:
        for entry in formatted:
            fh.write(json.dumps(entry))
            fh.write('\n')
    return path


def cleanup_jsonl(jsonl_path: Path) -> None:
    """Remove a temporary JSONL file if cleanup enabled."""
    if _constants.CLEANUP_TEMP_FILES and jsonl_path.exists():
        jsonl_path.unlink()
