# isort: skip_file
"""Internal helper functions for batch adapters."""

import logging
import re
from typing import Any

import dspy
from litellm import get_llm_provider

from modaic_cli.modaic.batch.clients._base import BatchClient
from modaic_cli.modaic.batch.types import (
    BatchRequestItem,
    BatchResponse,
    FailedPrediction,
    ResultItem,
)


logger = logging.getLogger(__name__)

_PARSE_ERRORS = (ValueError, KeyError, TypeError, IndexError, AttributeError)


def extract_request_index(raw_res: dict) -> int:
    """Extract the numeric index from a 'request-N' custom_id.

    Returns:
        The parsed integer index, or 0 on failure.
    """
    custom_id = raw_res.get('custom_id')
    if not isinstance(custom_id, str) or not custom_id.startswith('request-'):
        return 0
    try:
        return int(custom_id.split('-')[-1])
    except (ValueError, IndexError):
        return 0


def format_single_request(
    adapter: dspy.Adapter,
    predictor: dspy.Predict,
    idx: int,
    inputs: dict,
) -> BatchRequestItem:
    """Format one input into a BatchRequestItem.

    Returns:
        The formatted BatchRequestItem.
    """
    prep = predictor._forward_preprocess(**inputs)  # noqa: SLF001 - required: DSPy internal hook for batch preprocessing
    lm, lm_config = prep[0], prep[1]
    with dspy.settings.context(send_stream=None):
        processed = adapter._call_preprocess(lm, lm_config, prep[2], inputs)  # noqa: SLF001 - required: DSPy internal hook
        messages = adapter.format(processed, prep[3], inputs)
    return BatchRequestItem(
        id=f'request-{idx}',
        model=get_llm_provider(lm.model)[0],
        messages=messages,
        lm_kwargs=lm_config,
    )


def parse_single_result(
    adapter: dspy.Adapter,
    predictor: dspy.Predict,
    idx: int,
    inputs: dict,
    result_item: ResultItem,
) -> dspy.Prediction | FailedPrediction:
    """Parse one ResultItem back into a dspy.Prediction.

    Returns:
        A Prediction on success or FailedPrediction on empty output.
    """
    prep = predictor._forward_preprocess(**inputs)  # noqa: SLF001 - required: DSPy internal hook for batch preprocessing
    lm, lm_config = prep[0], prep[1]
    processed = adapter._call_preprocess(lm, lm_config, prep[2], inputs)  # noqa: SLF001 - required: DSPy internal hook

    parsed = adapter._call_postprocess(  # noqa: SLF001 - required: DSPy internal hook
        processed,
        prep[2],
        [_build_output_dict(result_item)],
        lm,
        lm_config,
    )
    if parsed:
        return dspy.Prediction(**parsed[0])
    return FailedPrediction(error='empty output', index=idx)


def _build_output_dict(result_item: ResultItem) -> dict[str, Any]:
    """Build the output dict that _call_postprocess expects.

    Returns:
        A dict with text, logprobs, and tool_calls keys.
    """
    text = re.sub(r'([^\n])(\[\[\s*##)', r'\1\n\2', result_item['text'])
    output: dict[str, Any] = {'text': text}
    logprobs = result_item.get('logprobs')
    if logprobs is not None:
        output['logprobs'] = logprobs
    tool_calls = result_item.get('tool_calls')
    if tool_calls is not None:
        output['tool_calls'] = tool_calls
    return output


def collect_and_sort_results(
    batch_result: BatchResponse,
    batch_client: BatchClient,
) -> list[ResultItem | None]:
    """Combine, sort, and parse raw batch results into ResultItems.

    Returns:
        A list of ResultItem or None for each result.
    """
    all_raw = list(batch_result.results)
    if batch_result.errors:
        all_raw.extend(batch_result.errors)

    sorted_raw = sorted(all_raw, key=extract_request_index)
    parsed: list[ResultItem | None] = []
    for raw in sorted_raw:
        try:
            parsed.append(batch_client.parse(raw))
        except _PARSE_ERRORS:
            parsed.append(None)
    return parsed


def extract_consistent_globals(
    requests: list[BatchRequestItem],
) -> tuple[str | None, dict | None]:
    """Extract consistent model and lm_kwargs across all requests.

    Returns:
        A tuple of (model or None, lm_kwargs or None).
    """
    if not requests:
        return None, None
    first_model = requests[0]['model']
    first_kwargs = requests[0]['lm_kwargs']
    all_same_model = all(req['model'] == first_model for req in requests)
    all_same_kwargs = all(req['lm_kwargs'] == first_kwargs for req in requests)
    return (
        first_model if all_same_model else None,
        first_kwargs if all_same_kwargs else None,
    )


def verify_result_count(
    result_items: list[ResultItem | None],
    inputs: list[dict],
) -> None:
    """Raise if result count doesn't match input count.

    Raises:
        RuntimeError: If the number of results does not match inputs.
    """
    if len(result_items) == len(inputs):
        return
    logger.error(
        'Batch result count mismatch: expected=%d got=%d',
        len(inputs),
        len(result_items),
    )
    msg = (
        f'Batch result count mismatch: expected {len(inputs)}, got {len(result_items)}'
    )
    raise RuntimeError(
        msg,
    )
