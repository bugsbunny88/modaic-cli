"""Shared parsing helpers for batch client responses."""

import json
from typing import Any

from modaic_cli.modaic.batch.types import ResultItem


def extract_choice_result(choice: dict) -> ResultItem:
    """Extract a ResultItem from an API response choice dict.

    Works for OpenAI, Azure, Together, and Fireworks
    response formats where the choice contains a message
    with content, and optionally logprobs and tool_calls.

    Args:
        choice: A single choice dict from the API response.

    Returns:
        A ResultItem with text and optional fields.
    """
    msg = choice.get('message', {})
    parsed: ResultItem = {
        'text': msg.get('content', ''),
    }
    logprobs_val = choice.get('logprobs')
    if logprobs_val is not None:
        parsed['logprobs'] = logprobs_val
    tool_calls_val = msg.get('tool_calls')
    if tool_calls_val is not None:
        parsed['tool_calls'] = tool_calls_val
    return parsed


def parse_jsonl_text(text: str) -> list[dict[str, Any]]:
    """Parse a JSONL string into a list of dicts.

    Args:
        text: JSONL content as a single string.

    Returns:
        List of parsed JSON objects.
    """
    # fmt: off
    return [
        json.loads(line)
        for line in text.strip().split('\n')
        if line.strip()
    ]
    # fmt: on


def extract_batch_errors(
    batch_obj: Any,  # noqa: ANN401 - generic: accepts different SDK batch objects
) -> list[dict]:
    """Extract structured errors from a batch object.

    Handles both list-style and .data-attribute-style
    error collections from the OpenAI/Together SDKs.

    Args:
        batch_obj: The batch object from the SDK.

    Returns:
        A list of error dicts.
    """
    batch_errors = getattr(batch_obj, 'errors', None)
    if not batch_errors:
        return []
    entries = _resolve_error_entries(batch_errors)
    if not isinstance(entries, list):
        return []
    return [_format_single_error(err) for err in entries]


def _resolve_error_entries(batch_errors: Any) -> Any:  # noqa: ANN401 - generic: SDK error types vary by provider
    """Unwrap .data attribute if present.

    Returns:
        The unwrapped error entries.
    """
    if hasattr(batch_errors, 'data'):
        return batch_errors.data
    return batch_errors


def _format_single_error(err: Any) -> dict:  # noqa: ANN401 - generic: SDK error objects vary by provider
    """Format one error entry into a dict.

    Returns:
        A dict with a batch_error key.
    """
    err_detail: dict = {}
    for attr in ('code', 'message', 'param'):
        if hasattr(err, attr):
            err_detail[attr] = getattr(err, attr)
    if err_detail:
        return {'batch_error': err_detail}
    return {'batch_error': str(err)}
