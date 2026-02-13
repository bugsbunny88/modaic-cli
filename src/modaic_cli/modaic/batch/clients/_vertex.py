"""Vertex AI batch client (stub)."""

from __future__ import annotations

from typing import TYPE_CHECKING
from typing import Any
from typing import Final

from modaic_cli.modaic.batch.clients import _base
from modaic_cli.modaic.batch.clients import _constants


if TYPE_CHECKING:
    from modaic_cli.modaic.batch import types


_NOT_IMPLEMENTED_MSG: Final = 'Vertex AI batch not implemented yet'


class VertexAIBatchClient(_base.BatchClient):
    """Batch client for Vertex AI (stub)."""

    provider: str = 'vertex_ai'

    def __init__(
        self,
        api_key: str | None = None,
        poll_interval: float = 30.0,
        max_poll_time: str = _constants.DEFAULT_POLL_TIME,
        status_callback: _base.StatusCallback = None,
    ) -> None:
        """Initialize Vertex AI batch client."""
        super().__init__(
            api_key=api_key,
            poll_interval=poll_interval,
            max_poll_time=max_poll_time,
            status_callback=status_callback,
        )

    def format(
        self,
        batch_request: types.BatchRequest,
    ) -> list[dict]:
        """Format is not yet available."""
        raise NotImplementedError(
            _NOT_IMPLEMENTED_MSG,
        )

    async def get_results(
        self,
        batch_id: str,
    ) -> types.BatchResponse:
        """Results retrieval is not yet available."""
        raise NotImplementedError(
            _NOT_IMPLEMENTED_MSG,
        )

    async def get_status(
        self,
        batch_id: str,
    ) -> tuple[str, int | None]:
        """Status checking is not yet available."""
        raise NotImplementedError(
            _NOT_IMPLEMENTED_MSG,
        )

    def parse(
        self,
        raw_result: dict[str, Any],
    ) -> types.ResultItem:
        """Raise because parsing is not yet available."""
        raise NotImplementedError(
            _NOT_IMPLEMENTED_MSG,
        )
