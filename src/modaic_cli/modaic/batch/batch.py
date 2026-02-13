# isort: skip_file
"""Public API for batch processing with DSPy predictors."""

import asyncio
import logging
from typing import TYPE_CHECKING

import dspy
from litellm import get_llm_provider

from modaic_cli.modaic.batch._polling import BatchPollingConfig
from modaic_cli.modaic.batch.types import ABatchResult, BatchResponse
from modaic_cli.modaic.batch._providers import (
    get_batch_client,
    get_batch_context,
    CLIENTS,
)
from modaic_cli.modaic.batch._adapters import get_batch_adapter
from modaic_cli.modaic.batch._progress import BatchProgressDisplay

if TYPE_CHECKING:
    from modaic_cli.modaic.batch.clients._base import BatchClient


logger = logging.getLogger(__name__)


async def abatch(
    predictor: dspy.Predict,
    inputs: list[dict],
    *,
    show_progress: bool = True,
    polling: BatchPollingConfig | None = None,
) -> list[ABatchResult]:
    """Submit a batch of inputs and wait for completion.

    Args:
        predictor: A dspy.Predict instance to use for processing.
        inputs: A list of input dictionaries for the predictor.
        show_progress: Show a progress display while waiting.
        polling: Polling configuration (interval, timeout, callback).

    Returns:
        A list of ABatchResult objects, one per input.
    """
    polling = polling or BatchPollingConfig()
    provider, api_key = get_batch_context(predictor)

    client = get_batch_client(
        provider,
        api_key=api_key,
        poll_interval=polling.poll_interval,
        max_poll_time=polling.max_poll_time,
        status_callback=polling.status_callback,
    )

    if show_progress:
        return await _run_with_display(
            BatchProgressDisplay(len(inputs), provider, polling.status_callback),
            client,
            predictor,
            inputs,
        )

    adapter = get_batch_adapter()
    return await adapter(predictor, inputs, client, show_progress=False)


async def submit_batch_job(
    predictor: dspy.Predict,
    inputs: list[dict],
) -> str:
    """Submit a batch job and return the batch ID immediately.

    Args:
        predictor: A dspy.Predict instance to use for processing.
        inputs: A list of input dictionaries for the predictor.

    Returns:
        The batch_id string for tracking the job.
    """
    provider, api_key = get_batch_context(predictor)
    batch_client = get_batch_client(provider, api_key=api_key)
    batch_adapter = get_batch_adapter()

    batch_request = batch_adapter.format(predictor, inputs)
    return await batch_client.submit(batch_request)


async def aget_batch_status(
    batch_id: str,
    provider: str,
    api_key: str | None = None,
) -> tuple[str, int | None]:
    """Get the status of a batch job.

    Args:
        batch_id: The batch ID to check.
        provider: The provider name (e.g. 'openai', 'together_ai').
        api_key: Optional API key for the provider.

    Returns:
        Tuple of (status string, progress percentage or None).
    """
    batch_client = get_batch_client(provider, api_key=api_key)
    return await batch_client.get_status(batch_id)


async def aget_batch_results(
    batch_id: str,
    provider: str,
    api_key: str | None = None,
) -> BatchResponse:
    """Get the results of a completed batch job.

    Args:
        batch_id: The batch ID to get results for.
        provider: The provider name (e.g. 'openai', 'together_ai').
        api_key: Optional API key for the provider.

    Returns:
        BatchResponse containing the results.
    """
    batch_client = get_batch_client(provider, api_key=api_key)
    return await batch_client.get_results(batch_id)


async def acancel_batch(
    batch_id: str,
    provider: str,
    api_key: str | None = None,
) -> bool:
    """Cancel a batch job.

    Args:
        batch_id: The batch ID to cancel.
        provider: The provider name (e.g. 'openai', 'together_ai').
        api_key: Optional API key for the provider.

    Returns:
        True if cancellation was successful.
    """
    batch_client = get_batch_client(provider, api_key=api_key)
    return await batch_client.cancel(batch_id)


def supports_abatch(lm_or_model: dspy.LM | str) -> bool:
    """Check if the given LM or model string supports batching.

    Returns:
        True if the provider supports batch processing.
    """
    model = lm_or_model.model if isinstance(lm_or_model, dspy.LM) else lm_or_model
    _, provider, _, _ = get_llm_provider(model)
    return provider in CLIENTS


async def _run_with_display(
    display: BatchProgressDisplay,
    client: 'BatchClient',
    predictor: dspy.Predict,
    inputs: list[dict],
) -> list[ABatchResult]:
    """Run batch with a rich live progress display.

    Returns:
        A list of ABatchResult objects from the batch run.
    """
    from rich.live import Live  # noqa: PLC0415 - lazy: heavy import

    client.status_callback = display.update
    adapter = get_batch_adapter()

    with Live(display.make_panel(), refresh_per_second=4) as live:
        task = asyncio.create_task(
            adapter(predictor, inputs, client, show_progress=False),
        )
        while not task.done():
            live.update(display.make_panel())
            await asyncio.sleep(0.5)
        return await task
