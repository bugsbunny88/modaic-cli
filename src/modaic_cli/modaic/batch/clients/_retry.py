"""Network retry logic for batch client operations."""

import asyncio
import logging
import random
import types
from collections.abc import Callable
from typing import Any

from modaic_cli.modaic.batch.clients._constants import BACKOFF_BASE
from modaic_cli.modaic.batch.clients._constants import BACKOFF_JITTER_MAX
from modaic_cli.modaic.batch.clients._constants import DEFAULT_MAX_RETRIES


logger = logging.getLogger(__name__)

# Try to import httpx for network error detection
try:
    import httpx
except ImportError:
    httpx = None  # type: ignore[assignment]


def _is_known_network_error(exc: Exception) -> bool:
    """Check httpx types and exception name/msg patterns.

    Returns:
        True if the exception is a known network error.
    """
    if httpx is not None:
        httpx_types = (
            httpx.ConnectError,
            httpx.ReadError,
            httpx.WriteError,
            httpx.PoolTimeout,
            httpx.TimeoutException,
            httpx.NetworkError,
        )
        if isinstance(exc, httpx_types):
            return True

    error_name = type(exc).__name__
    name_keywords = (
        'Connection',
        'Timeout',
        'ReadError',
        'WriteError',
        'RemoteDisconnected',
    )
    if any(kw in error_name for kw in name_keywords):
        return True
    error_msg = str(exc).lower()
    msg_keywords = (
        'connection',
        'timeout',
        'read error',
        'write error',
    )
    return any(kw in error_msg for kw in msg_keywords)


def _get_provider_sdk(provider_name: str) -> types.ModuleType | None:
    """Try to import the provider SDK module.

    Returns:
        The imported module, or None if not available.
    """
    import importlib  # noqa: PLC0415 - lazy: startup perf

    lower = provider_name.lower()
    module_name = None
    if 'openai' in lower:
        module_name = 'openai'
    elif 'anthropic' in lower:
        module_name = 'anthropic'
    if module_name is None:
        return None
    try:
        return importlib.import_module(module_name)
    except ImportError:
        return None


def _classify_network_error(
    exc: Exception,
    provider_name: str,
) -> bool:
    """Return True if exc is a retryable network error.

    Returns:
        True if the exception should trigger a retry.
    """
    if _is_known_network_error(exc):
        return True
    sdk = _get_provider_sdk(provider_name)
    if sdk is None:
        return False
    return isinstance(exc, sdk.APIConnectionError)


def _compute_backoff_delay(attempt: int) -> float:
    """Compute exponential backoff with jitter.

    Returns:
        The delay in seconds before the next retry.
    """
    base = BACKOFF_BASE ** (attempt + 1)
    jitter = random.random() * BACKOFF_JITTER_MAX  # noqa: S311 - jitter for backoff, not crypto
    return base + jitter


async def _retry_on_network_error(
    coro_func: Callable[..., Any],
    *args: Any,  # noqa: ANN401 - generic: variadic passthrough to coro_func
    max_retries: int = DEFAULT_MAX_RETRIES,
    provider_name: str = 'provider',
    **kwargs: Any,  # noqa: ANN401 - generic: variadic passthrough to coro_func
) -> Any:  # noqa: ANN401 - generic: return type depends on coro_func
    """Retry an async callable on network/connection errors.

    Uses exponential backoff with jitter between retries.

    Args:
        coro_func: The async function to call.
        args: Positional arguments for coro_func.
        max_retries: Maximum number of attempts.
        provider_name: Name for logging.
        kwargs: Keyword arguments for coro_func.

    Returns:
        The result of coro_func.
    """
    attempt = 0
    while attempt < max_retries:
        try:
            return await coro_func(*args, **kwargs)
        except Exception as exc:
            is_network = _classify_network_error(
                exc,
                provider_name,
            )
            is_last = attempt == max_retries - 1
            if not is_network or is_last:
                logger.exception(
                    '%s failed (attempt %d/%d)',
                    provider_name,
                    attempt + 1,
                    max_retries,
                )
                raise
            delay = _compute_backoff_delay(attempt)
            logger.warning(
                '%s network error (attempt %d/%d): %s. Retrying in %.2fs',
                provider_name,
                attempt + 1,
                max_retries,
                exc,
                delay,
            )
            await asyncio.sleep(delay)
        attempt += 1
    return None
