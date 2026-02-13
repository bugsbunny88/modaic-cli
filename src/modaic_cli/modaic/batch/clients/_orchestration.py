"""Batch job orchestration: submit, poll, and failure handling."""

import asyncio
import json
import logging

from modaic_cli.modaic.batch.clients import _constants
from modaic_cli.modaic.batch.clients._base import BatchClient
from modaic_cli.modaic.batch.types import BatchRequest
from modaic_cli.modaic.batch.types import BatchResponse


logger = logging.getLogger(__name__)


async def submit_and_wait(
    client: BatchClient,
    batch_request: BatchRequest,
) -> BatchResponse:
    """Submit a batch job and poll until completion.

    Args:
        client: The batch client.
        batch_request: The request to submit.

    Returns:
        BatchResponse with results.
    """
    batch_id = await client.submit(batch_request)
    return await _poll_until_done(
        client,
        batch_id,
        batch_request,
    )


async def _poll_until_done(
    client: BatchClient,
    batch_id: str,
    batch_request: BatchRequest,
) -> BatchResponse:
    """Poll loop for batch completion.

    Returns:
        A BatchResponse when the job completes.

    Raises:
        TimeoutError: If the job exceeds max_poll_time.
    """
    import time  # noqa: PLC0415 - lazy: startup perf

    num_req = len(batch_request['requests'])
    start_time = time.time()
    waited = 0
    while waited < client._max_poll_time_s:  # noqa: SLF001 - internal: accessing base client poll configuration
        status, _progress = await _tracked_status(
            client,
            batch_id,
            num_req,
            start_time,
        )
        if status.lower() == _constants.STATUS_COMPLETED:
            return await client.get_results(batch_id)
        if status.lower() in _constants.TERMINAL_FAILURE_STATUSES:
            await handle_batch_failure(
                client,
                batch_id,
                status,
            )
        await asyncio.sleep(client.poll_interval)
        waited += client.poll_interval

    msg = f'Batch {batch_id} did not complete within {client.max_poll_time}'
    raise TimeoutError(
        msg,
    )


async def _tracked_status(
    client: BatchClient,
    batch_id: str,
    num_requests: int,
    start_time: float,
) -> tuple[str, int | None]:
    """Get status with failure tracking and callback.

    Returns:
        A tuple of (status string, progress or None).
    """
    try:
        status, progress = await client.get_status(
            batch_id,
        )
    except (OSError, ValueError, RuntimeError) as exc:
        return _on_status_failure(
            client,
            batch_id,
            exc,
        )
    client._consecutive_failures = 0  # noqa: SLF001 - internal: resetting failure counter on success
    if client.status_callback is not None:
        import time  # noqa: PLC0415 - lazy: startup perf

        elapsed = time.time() - start_time
        metadata = {
            'provider': client.provider,
            'num_requests': num_requests,
            'elapsed_time': elapsed,
        }
        client.status_callback(
            batch_id,
            status,
            progress,
            metadata,
        )
    return status, progress


def _on_status_failure(
    client: BatchClient,
    batch_id: str,
    exc: Exception,
) -> tuple[str, int | None]:
    """Handle a failed status check.

    Returns:
        A tuple of (in_progress status, None).
    """
    import warnings  # noqa: PLC0415 - lazy: startup perf

    logger.warning(
        'Status check failed: %s %s: %s',
        client.provider,
        batch_id,
        exc,
    )
    client._consecutive_failures += 1  # noqa: SLF001 - internal: tracking status check failures
    threshold = _constants.FAILURE_WARN_THRESHOLD
    if client._consecutive_failures >= threshold:  # noqa: SLF001 - internal: tracking status check failures
        warnings.warn(
            f'Status check failed '
            f'{client._consecutive_failures} times '  # noqa: SLF001 - internal: tracking status check failures
            f'for {batch_id} ({client.provider})',
            RuntimeWarning,
            stacklevel=2,
        )
    return _constants.STATUS_IN_PROGRESS, None


async def handle_batch_failure(
    client: BatchClient,
    batch_id: str,
    status: str,
) -> None:
    """Handle a failed/cancelled/expired batch job.

    Args:
        client: The batch client.
        batch_id: The failed batch ID.
        status: The terminal status string.

    Raises:
        RuntimeError: Always, with failure details.
    """
    try:
        failure_resp = await client.get_results(batch_id)
    except Exception as fetch_exc:
        msg = (
            f'Batch job {batch_id} failed: {status}. '
            f'Could not fetch details: {fetch_exc}'
        )
        raise RuntimeError(
            msg,
        ) from fetch_exc
    error_msg = _build_failure_message(
        client,
        batch_id,
        status,
        failure_resp,
    )
    raise RuntimeError(error_msg)


def _build_failure_message(
    client: BatchClient,
    batch_id: str,
    status: str,
    failure_resp: BatchResponse,
) -> str:
    """Build a detailed error message from failure.

    Returns:
        The formatted error message string.
    """
    base_msg = f'Batch job {batch_id} failed: {status}'
    all_errors = failure_resp.errors or []
    if not all_errors:
        return f'{base_msg}\nNo error details. Check {client.provider} dashboard.'
    display = [
        err_item.get(
            'batch_error',
            err_item.get('error', err_item),
        )
        for err_item in all_errors[: _constants.ERROR_DISPLAY_LIMIT]
    ]
    detail_str = json.dumps(display, indent=2)
    return f'{base_msg}\nErrors:\n{detail_str}'
