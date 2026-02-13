# isort: skip_file
import logging
from collections.abc import Callable, Mapping
from types import MappingProxyType

import dspy
from litellm import get_llm_provider

from modaic_cli.modaic.batch.clients._anthropic import AnthropicBatchClient
from modaic_cli.modaic.batch.clients._azure import AzureBatchClient
from modaic_cli.modaic.batch.clients._base import BatchClient
from modaic_cli.modaic.batch.clients._fireworks import FireworksBatchClient
from modaic_cli.modaic.batch.clients._openai import OpenAIBatchClient
from modaic_cli.modaic.batch.clients._together import TogetherBatchClient
from modaic_cli.modaic.batch.clients._azure import AzureConnectionConfig


logger = logging.getLogger(__name__)

StatusCallback = Callable[[str, str, int | None, dict], None]

CLIENTS: Mapping[str, type[BatchClient]] = MappingProxyType({
    'openai': OpenAIBatchClient,
    'anthropic': AnthropicBatchClient,
    'together_ai': TogetherBatchClient,
    'azure': AzureBatchClient,
    'fireworks_ai': FireworksBatchClient,
})


def get_batch_client(
    provider: str,
    api_key: str | None = None,
    poll_interval: float = 30.0,
    max_poll_time: str = '24h',
    status_callback: StatusCallback | None = None,
) -> BatchClient:
    """Get a batch client for the given provider.

    Returns:
        The configured BatchClient instance.

    Raises:
        ValueError: If the provider does not support batching.
    """
    if provider not in CLIENTS:
        supported = list(CLIENTS.keys())
        msg = (
            f"Provider '{provider}' does not support "
            f'batching. Supported providers: {supported}'
        )
        raise ValueError(
            msg,
        )
    logger.debug(
        'Creating batch client: provider=%s poll_interval=%s max_poll_time=%s',
        provider,
        poll_interval,
        max_poll_time,
    )
    if provider == 'azure':
        return AzureBatchClient(
            connection=AzureConnectionConfig(api_key=api_key),
            poll_interval=poll_interval,
            max_poll_time=max_poll_time,
            status_callback=status_callback,
        )
    return CLIENTS[provider](
        api_key=api_key,
        poll_interval=poll_interval,
        max_poll_time=max_poll_time,
        status_callback=status_callback,
    )


def get_batch_context(predictor: dspy.Predict) -> tuple[str, str | None]:
    """Extract provider and API key from predictor or settings.

    Returns:
        A tuple of (provider name, api_key or None).

    Raises:
        ValueError: If no LM is configured.
    """
    lm = getattr(predictor, 'lm', None) or dspy.settings.lm
    if lm is None:
        msg = (
            'No LM is loaded. Please configure the LM '
            'using `dspy.configure(lm=dspy.LM(...))`. '
            'e.g, `dspy.configure(lm=dspy.LM('
            "'openai/gpt-4o-mini'))`"
        )
        raise ValueError(
            msg,
        )

    model = lm.model
    _, provider, _, _ = get_llm_provider(model)
    api_key = getattr(lm, 'kwargs', {}).get('api_key')
    return provider, api_key
