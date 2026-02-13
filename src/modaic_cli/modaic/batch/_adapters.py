# isort: skip_file
"""Batch adapter classes that bridge DSPy adapters to batch API clients."""

import logging
from types import MappingProxyType

import dspy

from modaic_cli.modaic.batch.clients._base import BatchClient
from modaic_cli.modaic.batch.clients._orchestration import submit_and_wait
from modaic_cli.modaic.batch.types import (
    ABatchResult,
    BatchRequest,
    FailedPrediction,
    ResultItem,
)
from modaic_cli.modaic.batch._batch_helpers import (
    format_single_request,
    parse_single_result,
    collect_and_sort_results,
    verify_result_count,
    extract_consistent_globals,
)


logger = logging.getLogger(__name__)

_PARSE_ERRORS = (ValueError, KeyError, TypeError, IndexError, AttributeError)


class BatchAdapter:
    """
    Base batch adapter bridging DSPy adapter logic to batch processing.

    Responsible for creating BatchRequests from predictors/inputs and
    parsing ResultItems back into DSPy Predictions.
    """

    adapter: dspy.Adapter

    async def __call__(
        self,
        predictor: dspy.Predict,
        inputs: list[dict],
        batch_client: BatchClient,
        *,
        show_progress: bool = True,  # noqa: ARG002 - interface parameter used by subclasses
    ) -> list[ABatchResult]:
        """Execute a batch job: format, submit, and parse results.

        Returns:
            A list of ABatchResult objects, one per input.
        """
        batch_request = self.format(predictor, inputs)
        batch_response = await submit_and_wait(
            batch_client,
            batch_request,
        )
        result_items = collect_and_sort_results(batch_response, batch_client)
        verify_result_count(result_items, inputs)

        return [
            ABatchResult(prediction=pred, messages=req['messages'])
            for pred, req in zip(
                self.parse(predictor, inputs, result_items),
                batch_request['requests'],
                strict=True,
            )
        ]

    def format(
        self,
        predictor: dspy.Predict,
        inputs_list: list[dict],
    ) -> BatchRequest:
        """Create a BatchRequest from a predictor and list of inputs.

        Returns:
            The formatted BatchRequest.
        """
        logger.debug(
            'Formatting batch request with %d inputs',
            len(inputs_list),
        )
        requests = [
            format_single_request(self.adapter, predictor, idx, inputs)
            for idx, inputs in enumerate(inputs_list)
        ]
        global_model, global_kwargs = extract_consistent_globals(requests)
        return BatchRequest(
            requests=requests,
            model=global_model,
            lm_kwargs=global_kwargs,
        )

    def parse(
        self,
        predictor: dspy.Predict,
        inputs_list: list[dict],
        result_items: list[ResultItem | None],
    ) -> list[dspy.Prediction | FailedPrediction]:
        """Parse ResultItems back into DSPy Predictions.

        Returns:
            A list of Prediction or FailedPrediction objects.
        """
        predictions: list[dspy.Prediction | FailedPrediction] = []

        for idx, (inputs, single_result) in enumerate(
            zip(inputs_list, result_items, strict=True),
        ):
            if single_result is None:
                predictions.append(
                    FailedPrediction(
                        error='API level failure or parse error',
                        index=idx,
                    ),
                )
                continue
            try:
                predictions.append(
                    parse_single_result(
                        self.adapter,
                        predictor,
                        idx,
                        inputs,
                        single_result,
                    ),
                )
            except _PARSE_ERRORS as exc:
                predictions.append(
                    FailedPrediction(error=str(exc), index=idx),
                )

        return predictions


class BatchJSONAdapter(BatchAdapter):
    """BatchAdapter that uses JSONAdapter for structured output parsing."""

    def __init__(self) -> None:
        self.adapter = dspy.JSONAdapter()


class BatchChatAdapter(BatchAdapter):
    """BatchAdapter with ChatAdapter and fallback to JSONAdapter."""

    def __init__(self) -> None:
        self.adapter = dspy.ChatAdapter()

    async def __call__(
        self,
        predictor: dspy.Predict,
        inputs: list[dict],
        batch_client: BatchClient,
        *,
        show_progress: bool = True,
    ) -> list[ABatchResult]:
        """Execute batch with ChatAdapter, retry failures with JSONAdapter.

        Returns:
            A list of ABatchResult objects, one per input.
        """
        first_pass = await super().__call__(
            predictor,
            inputs,
            batch_client,
            show_progress=show_progress,
        )
        failed_indices, failed_inputs = _collect_failures(
            first_pass,
            inputs,
        )

        if not failed_inputs:
            return first_pass

        logger.info(
            'Retrying failures with JSONAdapter: failures=%d',
            len(failed_inputs),
        )
        retry_pass = await BatchJSONAdapter()(
            predictor,
            failed_inputs,
            batch_client,
            show_progress=show_progress,
        )
        return _merge_retries(first_pass, failed_indices, retry_pass)


def _collect_failures(
    batch_results: list[ABatchResult],
    inputs: list[dict],
) -> tuple[list[int], list[dict]]:
    """Collect failed prediction indices and their original inputs.

    Returns:
        A tuple of (failed indices, failed input dicts).
    """
    failed_indices: list[int] = []
    failed_inputs: list[dict] = []
    for batch_res in batch_results:
        pred = batch_res['prediction']
        if isinstance(pred, FailedPrediction):
            failed_indices.append(pred.index)
            failed_inputs.append(inputs[pred.index])
    return failed_indices, failed_inputs


def _merge_retries(
    original: list[ABatchResult],
    failed_indices: list[int],
    retry_results: list[ABatchResult],
) -> list[ABatchResult]:
    """Merge retry results back into the original results list.

    Returns:
        The original list with failed entries replaced by retries.
    """
    for orig_idx, retry_res in zip(
        failed_indices,
        retry_results,
        strict=True,
    ):
        original[orig_idx] = retry_res
    return original


BATCH_ADAPTERS = MappingProxyType({
    dspy.ChatAdapter: BatchChatAdapter,
    dspy.JSONAdapter: BatchJSONAdapter,
})


def get_batch_adapter(
    dspy_adapter: dspy.Adapter | None = None,
) -> BatchAdapter:
    """Get the appropriate BatchAdapter for the given dspy Adapter.

    Returns:
        The matching BatchAdapter instance.
    """
    adapter = dspy_adapter or dspy.settings.adapter or dspy.ChatAdapter()
    adapter_type = type(adapter)

    if adapter_type not in BATCH_ADAPTERS:
        supported = [adapter_cls.__name__ for adapter_cls in BATCH_ADAPTERS]
        msg = f'No BatchAdapter for {adapter_type.__name__}. Supported: {supported}'
        raise NotImplementedError(
            msg,
        )

    logger.debug('Selected batch adapter: %s', adapter_type.__name__)
    return BATCH_ADAPTERS[adapter_type]()
