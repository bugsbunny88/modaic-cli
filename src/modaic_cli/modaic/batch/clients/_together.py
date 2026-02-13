"""Together AI batch client implementation."""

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

    from together import AsyncTogether


logger = logging.getLogger(__name__)


async def _fetch_together_results(
    sdk_client: AsyncTogether,
    batch_id: str,
) -> types.BatchResponse:
    """Retrieve and parse results from Together batch.

    Returns:
        A BatchResponse with parsed results.

    Raises:
        ValueError: If the batch is not in a terminal state.
    """
    batch = await sdk_client.batches.retrieve(batch_id)
    status = (batch.status or '').lower()
    if status not in _constants.TERMINAL_STATUSES:
        msg = f'Batch {batch_id} not terminal: {status}'
        raise ValueError(msg)
    errors = _parsing.extract_batch_errors(batch)
    successes = await _download_together_file(
        sdk_client,
        batch.output_file_id,
    )
    errors.extend(
        await _download_together_file(
            sdk_client,
            batch.error_file_id,
        ),
    )
    return types.BatchResponse(
        batch_id=batch_id,
        status=_constants.STATUS_COMPLETED,
        results=successes,
        errors=errors or None,
    )


async def _download_together_file(
    sdk_client: AsyncTogether,
    file_id: str | None,
) -> list[dict]:
    """Download a Together file to temp and parse JSONL.

    Returns:
        A list of parsed JSON objects.
    """
    if not file_id:
        return []
    tmp_path = await _stream_to_temp(sdk_client, file_id)
    return _read_and_cleanup_temp(tmp_path)


async def _stream_to_temp(
    sdk_client: AsyncTogether,
    file_id: str,
) -> str:
    """Stream file content to a temp file, return path.

    Returns:
        The path to the temporary file.
    """
    import tempfile  # noqa: PLC0415 - lazy: startup perf

    with tempfile.NamedTemporaryFile(
        mode='wb',
        suffix='.jsonl',
        delete=False,
    ) as temp_fh:
        tmp_path = temp_fh.name
        streaming = sdk_client.files
        async with streaming.with_streaming_response.content(
            id=file_id,
        ) as response:
            async for chunk in response.iter_bytes():
                temp_fh.write(chunk)
    return tmp_path


def _read_and_cleanup_temp(tmp_path: str) -> list[dict]:
    """Read JSONL from temp file and delete it.

    Returns:
        A list of parsed JSON objects.
    """
    from pathlib import Path  # noqa: PLC0415 - lazy: startup perf

    target = Path(tmp_path)
    try:
        text = target.read_text(
            encoding=_constants.ENCODING_UTF8,
        )
    except Exception:
        logger.debug('Failed to read temp file')
        raise
    finally:
        if target.exists():
            target.unlink()
    return _parsing.parse_jsonl_text(text)


async def _do_together_upload(
    sdk_client: AsyncTogether,
    jsonl_path: Path,
) -> str:
    """Upload file and create Together batch job.

    Returns:
        The batch job ID string.

    Raises:
        RuntimeError: If the batch ID cannot be retrieved.
    """
    file_obj = await sdk_client.files.upload(
        file=str(jsonl_path),
        purpose='batch-api',
        check=False,
    )
    batch = await sdk_client.batches.create(
        input_file_id=file_obj.id,
        endpoint=_constants.CHAT_COMPLETIONS_PATH,
    )
    if batch.job and batch.job.id:
        return batch.job.id
    msg = 'Failed to get batch ID from Together'
    raise RuntimeError(msg)


def _normalize_together_status(raw: str) -> str:
    """Map Together raw status to normalized form.

    Returns:
        The normalized status string.
    """
    mapping = {
        'validating': _constants.STATUS_IN_PROGRESS,
        'queued': _constants.STATUS_IN_PROGRESS,
        'running': _constants.STATUS_IN_PROGRESS,
        'processing': _constants.STATUS_IN_PROGRESS,
        'in_progress': _constants.STATUS_IN_PROGRESS,
        'completed': _constants.STATUS_COMPLETED,
        'failed': _constants.STATUS_FAILED,
        'error': _constants.STATUS_FAILED,
        'errored': _constants.STATUS_FAILED,
        'cancelled': _constants.STATUS_CANCELLED,
        'canceled': _constants.STATUS_CANCELLED,
        'cancelling': _constants.STATUS_CANCELLED,
        'canceling': _constants.STATUS_CANCELLED,
        'expired': _constants.STATUS_EXPIRED,
    }
    return mapping.get(raw, raw)


class TogetherBatchClient(_base.BatchClient):
    """Batch client for Together AI using the SDK."""

    provider: str = 'together_ai'

    def __init__(
        self,
        api_key: str | None = None,
        poll_interval: float = 30.0,
        max_poll_time: str = _constants.DEFAULT_POLL_TIME,
        status_callback: _base.StatusCallback = None,
    ) -> None:
        """Initialize with AsyncTogether client.

        Args:
            api_key: Together API key.
            poll_interval: Seconds between polls.
            max_poll_time: Max wait time like '24h'.
            status_callback: Optional progress callback.

        Raises:
            ValueError: If no Together API key is available.
        """
        import os  # noqa: PLC0415 - lazy: startup perf

        from together import AsyncTogether  # noqa: PLC0415 - lazy: optional dep

        resolved = (
            api_key or os.getenv('TOGETHERAI_API_KEY') or os.getenv('TOGETHER_API_KEY')
        )
        if not resolved:
            msg = 'TOGETHERAI_API_KEY or TOGETHER_API_KEY env is not set'
            raise ValueError(msg)
        super().__init__(
            api_key=resolved,
            poll_interval=poll_interval,
            max_poll_time=max_poll_time,
            status_callback=status_callback,
        )
        self._client = AsyncTogether(
            api_key=resolved,
            timeout=_constants.CLIENT_TIMEOUT,
        )

    async def cancel(self, batch_id: str) -> bool:
        """Cancel a Together AI batch job.

        Returns:
            True if cancellation succeeded, False otherwise.
        """
        try:
            await self._client.batches.cancel(batch_id)
        except Exception:
            logger.exception(
                'Together cancel failed: %s',
                batch_id,
            )
            return False
        return True

    def format(  # noqa: PLR6301 - interface method
        self,
        batch_request: types.BatchRequest,
    ) -> list[dict]:
        """Format for Together AI batch API.

        Returns:
            A list of formatted request dicts.
        """
        return [
            {
                'custom_id': req['id'],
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
        """Get results from a completed Together batch.

        Returns:
            A BatchResponse with parsed results.
        """
        return await _retry._retry_on_network_error(  # noqa: SLF001 - internal: package-private retry helper
            _fetch_together_results,
            self._client,
            batch_id,
            provider_name=self.provider,
        )

    async def get_status(
        self,
        batch_id: str,
    ) -> tuple[str, int | None]:
        """Get status of a Together AI batch job.

        Returns:
            A tuple of (normalized status, progress or None).
        """
        batch = await self._client.batches.retrieve(
            batch_id,
        )
        status = (batch.status or '').lower()
        normalized = _normalize_together_status(status)
        return normalized, batch.progress  # type: ignore[return-value]

    def parse(  # noqa: PLR6301 - interface method
        self,
        raw_result: dict[str, Any],
    ) -> types.ResultItem:
        """Parse Together AI batch result.

        Returns:
            The parsed ResultItem.

        Raises:
            ValueError: If the result has no choices.
        """
        response = raw_result.get('response', {})
        body = response.get('body', response)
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
        """Submit a batch job to Together AI.

        Returns:
            The batch ID string.
        """
        jsonl_path = _base.create_jsonl(
            self,
            batch_request,
        )
        try:
            return await _retry._retry_on_network_error(  # noqa: SLF001 - internal: package-private retry helper
                _do_together_upload,
                self._client,
                jsonl_path,
                provider_name=self.provider,
                max_retries=_constants.SUBMIT_MAX_RETRIES,
            )
        except Exception:
            logger.debug('Together submit failed')
            raise
        finally:
            _base.cleanup_jsonl(jsonl_path)
