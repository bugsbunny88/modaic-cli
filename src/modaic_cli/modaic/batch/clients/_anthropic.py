"""Anthropic batch client implementation."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING
from typing import Any
from typing import Final

from modaic_cli.modaic.batch import types
from modaic_cli.modaic.batch.clients import _base
from modaic_cli.modaic.batch.clients import _constants
from modaic_cli.modaic.batch.clients import _parsing
from modaic_cli.modaic.batch.clients import _retry


if TYPE_CHECKING:
    import anthropic


logger = logging.getLogger(__name__)

_KEY_TYPE: Final = 'type'


async def _fetch_anthropic_results(
    sdk_client: anthropic.AsyncAnthropic,
    api_key: str | None,
    batch_id: str,
) -> types.BatchResponse:
    """Retrieve and parse results from Anthropic batch.

    Returns:
        A BatchResponse with parsed results.

    Raises:
        ValueError: If the batch is not in a terminal state.
    """
    batch = await sdk_client.messages.batches.retrieve(
        batch_id,
    )
    ended_states = ('ended', 'canceling')
    if batch.processing_status not in ended_states:
        msg = f'Batch {batch_id} not terminal: {batch.processing_status}'
        raise ValueError(msg)
    if not batch.results_url:
        return types.BatchResponse(
            batch_id=batch_id,
            status=_constants.STATUS_COMPLETED,
            results=[],
            errors=None,
        )
    return await _download_anthropic_results(
        api_key,
        batch_id,
        batch.results_url,
    )


async def _download_anthropic_results(
    api_key: str | None,
    batch_id: str,
    results_url: str,
) -> types.BatchResponse:
    """Download JSONL results from Anthropic.

    Returns:
        A BatchResponse with successes and errors.
    """
    import httpx  # noqa: PLC0415 - lazy: optional dep

    async with httpx.AsyncClient(
        timeout=_constants.HTTPX_LONG_TIMEOUT,
    ) as client:
        resp = await client.get(
            results_url,
            headers={
                'x-api-key': api_key,
                'anthropic-version': '2023-06-01',
            },
        )
        resp.raise_for_status()
    successes, errors = _split_results(resp.text)
    return types.BatchResponse(
        batch_id=batch_id,
        status=_constants.STATUS_COMPLETED,
        results=successes,
        errors=errors or None,
    )


def _split_results(
    raw_text: str,
) -> tuple[list[dict], list[dict]]:
    """Split parsed JSONL into successes and errors.

    Returns:
        A tuple of (successes list, errors list).
    """
    successes: list[dict] = []
    errors: list[dict] = []
    error_types = ('errored', 'canceled', 'expired')
    for entry in _parsing.parse_jsonl_text(raw_text):
        if entry.get('result', {}).get(_KEY_TYPE, '') in error_types:
            errors.append(entry)
        else:
            successes.append(entry)
    return successes, errors


class AnthropicBatchClient(_base.BatchClient):
    """Batch client for Anthropic using the SDK."""

    provider: str = 'anthropic'

    def __init__(
        self,
        api_key: str | None = None,
        poll_interval: float = 30.0,
        max_poll_time: str = _constants.DEFAULT_POLL_TIME,
        status_callback: _base.StatusCallback = None,
    ) -> None:
        """Initialize with AsyncAnthropic client.

        Args:
            api_key: Anthropic API key.
            poll_interval: Seconds between polls.
            max_poll_time: Max wait time like '24h'.
            status_callback: Optional progress callback.
        """
        import os  # noqa: PLC0415 - lazy: startup perf

        import anthropic  # noqa: PLC0415 - lazy: optional dep

        resolved = api_key or os.getenv('ANTHROPIC_API_KEY')
        super().__init__(
            api_key=resolved,
            poll_interval=poll_interval,
            max_poll_time=max_poll_time,
            status_callback=status_callback,
        )
        self._client = anthropic.AsyncAnthropic(
            api_key=resolved,
            max_retries=_constants.DEFAULT_MAX_RETRIES,
            timeout=_constants.CLIENT_TIMEOUT,
        )

    async def cancel(self, batch_id: str) -> bool:
        """Cancel an Anthropic batch job.

        Returns:
            True if cancellation succeeded, False otherwise.
        """
        try:
            await self._client.messages.batches.cancel(
                batch_id,
            )
        except Exception:
            logger.exception(
                'Anthropic cancel failed: %s',
                batch_id,
            )
            return False
        return True

    def format(  # noqa: PLR6301 - interface method
        self,
        batch_request: types.BatchRequest,
    ) -> list[dict]:
        """Format for Anthropic batch API.

        Returns:
            A list of formatted request dicts.
        """
        formatted = []
        for req in batch_request['requests']:
            request_body = {
                'model': req['model'],
                'messages': req['messages'],
                **req['lm_kwargs'],
            }
            if 'max_tokens' not in request_body:
                request_body['max_tokens'] = _constants.ANTHROPIC_DEFAULT_MAX_TOKENS
            formatted.append({
                'custom_id': req['id'],
                'params': request_body,
            })
        return formatted

    async def get_results(
        self,
        batch_id: str,
    ) -> types.BatchResponse:
        """Get results from a completed Anthropic batch.

        Returns:
            A BatchResponse with parsed results.
        """
        return await _retry._retry_on_network_error(  # noqa: SLF001 - internal: package-private retry helper
            _fetch_anthropic_results,
            self._client,
            self.api_key,
            batch_id,
            provider_name=self.provider,
        )

    async def get_status(
        self,
        batch_id: str,
    ) -> tuple[str, int | None]:
        """Get status of an Anthropic batch job.

        Returns:
            A tuple of (status string, progress percentage or None).
        """
        batch = await self._client.messages.batches.retrieve(
            batch_id,
        )
        return _compute_anthropic_status(batch)

    def parse(  # noqa: PLR6301 - interface method
        self,
        raw_result: dict[str, Any],
    ) -> types.ResultItem:
        """Parse Anthropic batch result into ResultItem.

        Returns:
            The parsed ResultItem.
        """
        result_data = raw_result.get('result', {})
        result_type = result_data.get(_KEY_TYPE, '')
        _check_anthropic_result_type(result_type)
        return _extract_anthropic_content(result_data)

    async def submit(
        self,
        batch_request: types.BatchRequest,
    ) -> str:
        """Submit a batch job to Anthropic.

        Returns:
            The batch ID string.
        """
        formatted = self.format(batch_request)
        return await _retry._retry_on_network_error(  # noqa: SLF001 - internal: package-private retry helper
            self._client.messages.batches.create,
            requests=formatted,
            provider_name=self.provider,
        )


def _check_anthropic_result_type(
    result_type: str,
) -> None:
    """Raise if the result type indicates failure.

    Raises:
        ValueError: If the result type indicates an error.
    """
    error_map = {
        'errored': 'Batch request failed',
        'canceled': 'Batch request was canceled',
        'expired': 'Batch request expired',
    }
    msg = error_map.get(result_type)
    if msg:
        raise ValueError(msg)
    if result_type != 'succeeded':
        msg = f'Unknown result type: {result_type}'
        raise ValueError(
            msg,
        )


def _extract_anthropic_content(
    result_data: dict,
) -> types.ResultItem:
    """Extract text and tool calls from Anthropic result.

    Returns:
        A ResultItem with text and optional tool_calls.
    """
    blocks = result_data.get('message', {}).get(
        'content',
        [],
    )
    text_parts: list[str] = []
    tool_calls: list[dict] = []
    for block in blocks:
        if block.get(_KEY_TYPE) == 'text':
            text_parts.append(block.get('text', ''))
        elif block.get(_KEY_TYPE) == 'tool_use':
            tool_calls.append(block)
    output: types.ResultItem = {
        'text': ''.join(text_parts),
    }
    if tool_calls:
        output['tool_calls'] = tool_calls
    return output


def _compute_anthropic_status(
    batch: anthropic.types.MessageBatch,
) -> tuple[str, int | None]:
    """Compute normalized status and progress.

    Returns:
        A tuple of (normalized status, progress percentage).
    """
    counts = batch.request_counts
    total = (
        counts.canceled
        + counts.errored
        + counts.expired
        + counts.processing
        + counts.succeeded
    )
    pct = (
        int(
            (1 - counts.processing / total) * _constants.PERCENT_FULL,
        )
        if total > 0
        else 0
    )
    status = batch.processing_status
    if status == 'ended':
        return _constants.STATUS_COMPLETED, pct
    return _constants.STATUS_IN_PROGRESS, pct
