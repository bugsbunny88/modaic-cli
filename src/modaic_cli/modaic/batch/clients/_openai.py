"""OpenAI batch client implementation."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING
from typing import Any

from modaic_cli.modaic.batch import types
from modaic_cli.modaic.batch.clients import _base
from modaic_cli.modaic.batch.clients import _constants
from modaic_cli.modaic.batch.clients import _parsing
from modaic_cli.modaic.batch.clients import _retry


if TYPE_CHECKING:
    from pathlib import Path

    from openai import AsyncOpenAI


logger = logging.getLogger(__name__)


async def _upload_and_create_batch(
    sdk_client: AsyncOpenAI,
    jsonl_path: Path,
) -> tuple[str, str]:
    """Upload JSONL and create an OpenAI batch job.

    Returns:
        Tuple of (batch_id, input_file_id).
    """
    with jsonl_path.open('rb') as fh:
        file_obj = await sdk_client.files.create(
            file=fh,
            purpose=_constants.BATCH_PURPOSE,
        )
    batch = await sdk_client.batches.create(
        completion_window=_constants.COMPLETION_WINDOW,
        endpoint=_constants.CHAT_COMPLETIONS_PATH,
        input_file_id=file_obj.id,
    )
    return batch.id, file_obj.id


async def _fetch_results(
    sdk_client: AsyncOpenAI,
    batch_id: str,
) -> types.BatchResponse:
    """Retrieve and parse results from OpenAI batch.

    Returns:
        A BatchResponse with parsed results.

    Raises:
        ValueError: If the batch is not in a terminal state.
    """
    batch = await sdk_client.batches.retrieve(batch_id)
    if batch.status not in _constants.TERMINAL_STATUSES:
        msg = f'Batch {batch_id} not terminal: {batch.status}'
        raise ValueError(msg)
    errors = _parsing.extract_batch_errors(batch)
    successes = await _get_file_content(
        sdk_client,
        batch.output_file_id,
    )
    errors.extend(
        await _get_file_content(
            sdk_client,
            batch.error_file_id,
        ),
    )
    return types.BatchResponse(
        batch_id=batch_id,
        status=batch.status,
        results=successes,
        errors=errors or None,
    )


async def _get_file_content(
    sdk_client: AsyncOpenAI,
    file_id: str | None,
) -> list[dict]:
    """Download and parse a file by ID.

    Returns:
        A list of parsed JSON objects.
    """
    if not file_id:
        return []
    resp = await sdk_client.files.content(file_id)
    text = resp.content.decode(_constants.ENCODING_UTF8)
    return _parsing.parse_jsonl_text(text)


class OpenAIBatchClient(_base.BatchClient):
    """Batch client for OpenAI using the SDK."""

    provider: str = 'openai'

    def __init__(
        self,
        api_key: str | None = None,
        poll_interval: float = 30.0,
        max_poll_time: str = _constants.DEFAULT_POLL_TIME,
        status_callback: _base.StatusCallback = None,
    ) -> None:
        """Initialize with AsyncOpenAI client.

        Args:
            api_key: OpenAI API key.
            poll_interval: Seconds between polls.
            max_poll_time: Max wait time like '24h'.
            status_callback: Optional progress callback.
        """
        import os  # noqa: PLC0415 - lazy: startup perf

        from openai import AsyncOpenAI  # noqa: PLC0415 - lazy: optional dep

        resolved = api_key or os.getenv('OPENAI_API_KEY')
        super().__init__(
            api_key=resolved,
            poll_interval=poll_interval,
            max_poll_time=max_poll_time,
            status_callback=status_callback,
        )
        self._client = AsyncOpenAI(
            api_key=resolved,
            max_retries=_constants.DEFAULT_MAX_RETRIES,
            timeout=_constants.CLIENT_TIMEOUT,
        )
        self._file_ids: dict[str, str] = {}

    async def cancel(self, batch_id: str) -> bool:
        """Cancel an OpenAI batch job.

        Returns:
            True if cancellation succeeded, False otherwise.
        """
        try:
            await self._client.batches.cancel(batch_id)
        except Exception:
            logger.exception(
                'OpenAI cancel failed: %s',
                batch_id,
            )
            return False
        return True

    def format(  # noqa: PLR6301 - interface method
        self,
        batch_request: types.BatchRequest,
    ) -> list[dict]:
        """Format for OpenAI batch API.

        Returns:
            A list of formatted request dicts.
        """
        return [
            {
                'custom_id': req['id'],
                'method': 'POST',
                'url': _constants.CHAT_COMPLETIONS_PATH,
                'body': {
                    'model': req['model'],
                    'messages': req['messages'],
                    **req['lm_kwargs'],
                },
            }
            for req in batch_request['requests']
        ]

    async def get_results(
        self,
        batch_id: str,
    ) -> types.BatchResponse:
        """Get results from a completed OpenAI batch.

        Returns:
            A BatchResponse with parsed results.
        """
        return await _retry._retry_on_network_error(  # noqa: SLF001 - internal: package-private retry helper
            _fetch_results,
            self._client,
            batch_id,
            provider_name=self.provider,
        )

    async def get_status(
        self,
        batch_id: str,
    ) -> tuple[str, int | None]:
        """Get status of an OpenAI batch job.

        Returns:
            A tuple of (status string, progress percentage or None).
        """
        batch = await self._client.batches.retrieve(
            batch_id,
        )
        req_counts = batch.request_counts
        if req_counts is None:
            return batch.status, None  # type: ignore[return-value]
        total = req_counts.total
        done = req_counts.completed + req_counts.failed
        pct = (
            int(
                (done / total) * _constants.PERCENT_FULL,
            )
            if total > 0
            else 0
        )
        return batch.status, pct  # type: ignore[return-value]

    def parse(  # noqa: PLR6301 - interface method
        self,
        raw_result: dict[str, Any],
    ) -> types.ResultItem:
        """Parse OpenAI batch result into ResultItem.

        Returns:
            The parsed ResultItem.

        Raises:
            ValueError: If the result has no choices.
        """
        response = raw_result.get('response', {})
        body = response.get('body', {})
        choices = body.get('choices', [])
        if not choices:
            err = raw_result.get('error') or body.get('error', {})
            msg = f'Batch request failed: {err}'
            raise ValueError(
                msg,
            )
        return _parsing.extract_choice_result(choices[0])

    async def submit(
        self,
        batch_request: types.BatchRequest,
    ) -> str:
        """Submit a batch job to OpenAI.

        Returns:
            The batch ID string.
        """
        jsonl_path = _base.create_jsonl(
            self,
            batch_request,
        )
        try:
            bid, fid = await _retry._retry_on_network_error(  # noqa: SLF001 - internal: package-private retry helper
                _upload_and_create_batch,
                self._client,
                jsonl_path,
                provider_name=self.provider,
                max_retries=_constants.SUBMIT_MAX_RETRIES,
            )
        except Exception:
            logger.debug('OpenAI submit failed')
            raise
        finally:
            _base.cleanup_jsonl(jsonl_path)
        self._file_ids[bid] = fid
        return bid
