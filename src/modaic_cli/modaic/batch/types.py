"""Batch processing type definitions."""

from dataclasses import dataclass
from typing import Any
from typing import TypedDict

import dspy


class Message(TypedDict):
    """A chat message with role and content."""

    role: str
    content: str | list[dict]


class BatchRequestItem(TypedDict):
    """A single item in a batch request."""

    id: str
    model: str
    messages: list[Message]
    lm_kwargs: dict


@dataclass
class FailedPrediction:
    """Represents a failed prediction that can be retried with a different adapter."""

    error: str
    index: int  # Original index in the inputs list


class ABatchResult(TypedDict):
    """Result from processing a single batch item."""

    prediction: dspy.Prediction | FailedPrediction
    messages: list[Message]


class BatchRequest(TypedDict):
    """
    Common batch request format for all providers.

    Args:
        requests: List of batch request items.
        model: Model to use for the batch request if all
            requests have the same model. None means all
            requests have different models.
        lm_kwargs: LM kwargs to use for the batch request
            if all requests have the same LM kwargs. None
            means all requests have different LM kwargs.
    """

    requests: list[BatchRequestItem]
    model: str | None
    lm_kwargs: dict | None


class ResultItem(TypedDict, total=False):
    """
    Result item from a batch completion.

    The `text` field is required. Optional fields
    include `logprobs` and `tool_calls` which may be
    present depending on the request configuration.
    """

    text: str  # Required: the completion text
    logprobs: dict | None
    tool_calls: list[dict] | None


_REQUIRED_KEYS = ('text',)
_OPTIONAL_KEYS = ('logprobs', 'tool_calls')
ResultItem.__required_keys__ = frozenset(_REQUIRED_KEYS)
ResultItem.__optional_keys__ = frozenset(_OPTIONAL_KEYS)


@dataclass
class BatchResponse:
    """Result from a completed batch job (raw API response)."""

    batch_id: str
    status: str
    results: list[dict[str, Any]]
    errors: list[dict] | None = None
    raw_response: str | dict | None = None
