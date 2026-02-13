"""Fireworks AI batch client implementation."""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import TYPE_CHECKING
from typing import Any

import httpx

from modaic_cli.modaic.batch import types
from modaic_cli.modaic.batch.clients import _base
from modaic_cli.modaic.batch.clients import _constants
from modaic_cli.modaic.batch.clients import _parsing
from modaic_cli.modaic.batch.clients import _retry


if TYPE_CHECKING:
    from pathlib import Path


logger = logging.getLogger(__name__)

_BASE_URL = 'https://api.fireworks.ai/v1'


class _FireworksAPI:
    """Low-level Fireworks HTTP API operations."""

    def __init__(
        self,
        api_key: str,
        account_id: str,
    ) -> None:
        self._api_key = api_key
        self._account_id = account_id

    def headers(self) -> dict[str, str]:
        """Get auth headers.

        Returns:
            A dict with Authorization and Content-Type headers.
        """
        return {
            'Authorization': f'Bearer {self._api_key}',
            'Content-Type': 'application/json',
        }

    async def create_dataset(
        self,
        client: httpx.AsyncClient,
        dataset_id: str,
    ) -> None:
        """Create a dataset entry."""
        url = f'{_BASE_URL}/accounts/{self._account_id}/datasets'
        payload = {
            'datasetId': dataset_id,
            'dataset': {'userUploaded': {}},
        }
        resp = await client.post(
            url,
            headers=self.headers(),
            json=payload,
        )
        resp.raise_for_status()

    async def upload_file(
        self,
        client: httpx.AsyncClient,
        dataset_id: str,
        jsonl_path: Path,
    ) -> None:
        """Upload JSONL file to a dataset."""
        url = f'{_BASE_URL}/accounts/{self._account_id}/datasets/{dataset_id}:upload'
        auth = {'Authorization': f'Bearer {self._api_key}'}
        with jsonl_path.open('rb') as fh:
            files = {
                'file': (
                    jsonl_path.name,
                    fh,
                    'application/jsonl',
                ),
            }
            resp = await client.post(
                url,
                headers=auth,
                files=files,
            )
        resp.raise_for_status()

    async def wait_dataset_ready(
        self,
        client: httpx.AsyncClient,
        dataset_id: str,
    ) -> None:
        """Wait for dataset to be READY.

        Raises:
            TimeoutError: If the dataset is not ready within the limit.
            ValueError: If the dataset enters an unexpected state.
        """
        url = f'{_BASE_URL}/accounts/{self._account_id}/datasets/{dataset_id}'
        limit = _constants.DATASET_READY_POLL_LIMIT
        attempt = 0
        while attempt < limit:
            resp = await client.get(
                url,
                headers=self.headers(),
            )
            resp.raise_for_status()
            state = resp.json().get('state', '')
            if state == 'READY':
                return
            if state not in {'UPLOADING', 'STATE_UNSPECIFIED'}:
                msg = f'Dataset unexpected state: {state}'
                raise ValueError(msg)
            await asyncio.sleep(1)
            attempt += 1
        msg = f'Dataset {dataset_id} not READY within {limit}s'
        raise TimeoutError(msg)

    async def get_job(
        self,
        client: httpx.AsyncClient,
        batch_id: str,
    ) -> dict:
        """Fetch batch job info.

        Returns:
            The parsed job info dict.
        """
        url = f'{_BASE_URL}/accounts/{self._account_id}/batchInferenceJobs/{batch_id}'
        resp = await client.get(
            url,
            headers=self.headers(),
        )
        resp.raise_for_status()
        return resp.json()

    async def download_dataset(
        self,
        client: httpx.AsyncClient,
        dataset_id: str,
    ) -> tuple[list[dict], list[dict]]:
        """Download and parse result files.

        Returns:
            A tuple of (successes list, errors list).
        """
        url = (
            f'{_BASE_URL}/accounts/'
            f'{self._account_id}/datasets/'
            f'{dataset_id}:getDownloadEndpoint'
        )
        resp = await client.get(
            url,
            headers=self.headers(),
        )
        resp.raise_for_status()
        return await _parse_signed_urls(
            client,
            resp.json(),
        )


async def _parse_signed_urls(
    client: httpx.AsyncClient,
    download_info: dict,
) -> tuple[list[dict], list[dict]]:
    """Download and categorize from signed URLs.

    Returns:
        A tuple of (successes list, errors list).
    """
    urls_map = download_info.get(
        'filenameToSignedUrls',
        {},
    )
    fetched = await asyncio.gather(
        *[client.get(url) for url in urls_map.values()],
    )
    return _split_fw_results(urls_map, fetched)


def _split_fw_results(
    urls_map: dict,
    fetched: list,
) -> tuple[list[dict], list[dict]]:
    """Categorize fetched results into ok and errors.

    Returns:
        A tuple of (successes list, errors list).
    """
    successes: list[dict] = []
    errors: list[dict] = []
    for filename, resp in zip(urls_map, fetched, strict=True):
        resp.raise_for_status()
        if 'error' in filename.lower():
            errors.extend(
                _parsing.parse_jsonl_text(resp.text),
            )
        else:
            successes.extend(
                _parsing.parse_jsonl_text(resp.text),
            )
    return successes, errors


class FireworksBatchClient(_base.BatchClient):
    """Batch client for Fireworks AI via HTTP API."""

    provider: str = 'fireworks_ai'

    def __init__(
        self,
        api_key: str | None = None,
        poll_interval: float = 30.0,
        max_poll_time: str = _constants.DEFAULT_POLL_TIME,
        status_callback: _base.StatusCallback = None,
    ) -> None:
        """Initialize Fireworks client.

        Args:
            api_key: Fireworks API key.
            poll_interval: Seconds between polls.
            max_poll_time: Max wait time like '24h'.
            status_callback: Optional progress callback.

        Raises:
            ValueError: If required environment variables are missing.
        """
        import os  # noqa: PLC0415 - lazy: startup perf

        resolved = api_key or os.getenv('FIREWORKS_AI_API_KEY')
        if not resolved:
            msg = 'FIREWORKS_AI_API_KEY env is not set'
            raise ValueError(msg)
        account = os.getenv('FIREWORKS_ACCOUNT_ID')
        if not account:
            msg = 'FIREWORKS_ACCOUNT_ID env is not set'
            raise ValueError(msg)
        super().__init__(
            api_key=resolved,
            poll_interval=poll_interval,
            max_poll_time=max_poll_time,
            status_callback=status_callback,
        )
        self._api = _FireworksAPI(resolved, account)
        self._output_ids: dict[str, str] = {}

    async def cancel(  # noqa: PLR6301 - interface method
        self,
        _batch_id: str,
    ) -> bool:
        """Return False since Fireworks does not support cancellation."""
        return False

    def format(  # noqa: PLR6301 - interface method
        self,
        batch_request: types.BatchRequest,
    ) -> list[dict]:
        """Format for Fireworks batch API.

        Returns:
            A list of formatted request dicts.
        """
        return [
            {
                'custom_id': req['id'],
                'body': {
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
        """Get results from a completed Fireworks batch.

        Returns:
            A BatchResponse with parsed results.
        """
        return await _retry._retry_on_network_error(  # noqa: SLF001 - internal: package-private retry helper
            _do_get_results,
            self._api,
            self._output_ids,
            batch_id,
            provider_name=self.provider,
        )

    async def get_status(
        self,
        batch_id: str,
    ) -> tuple[str, int | None]:
        """Get status of a Fireworks batch job.

        Returns:
            A tuple of (status string, progress percentage or None).
        """
        async with httpx.AsyncClient(
            timeout=_constants.HTTPX_SHORT_TIMEOUT,
        ) as client:
            job = await self._api.get_job(
                client,
                batch_id,
            )
        raw = (job.get('state', '') or '').lower().removeprefix('job_state_')
        mapping = {
            'validating': _constants.STATUS_IN_PROGRESS,
            'pending': _constants.STATUS_IN_PROGRESS,
            'running': _constants.STATUS_IN_PROGRESS,
            'creating': _constants.STATUS_IN_PROGRESS,
            'writing_results': _constants.STATUS_IN_PROGRESS,
            'completed': _constants.STATUS_COMPLETED,
            'failed': _constants.STATUS_FAILED,
            'expired': _constants.STATUS_FAILED,
            'cancelled': _constants.STATUS_FAILED,
        }
        return (
            mapping.get(raw, raw),
            (job.get('jobProgress') or {}).get('percent'),
        )

    def parse(  # noqa: PLR6301 - interface method
        self,
        raw_result: dict[str, Any],
    ) -> types.ResultItem:
        """Parse Fireworks batch result.

        Returns:
            The parsed ResultItem.

        Raises:
            ValueError: If the result has no choices.
        """
        response = raw_result.get('response', {})
        choices = response.get('choices', [])
        if not choices:
            err = raw_result.get('error') or response.get('error')
            msg = f'Batch request failed: {err}'
            raise ValueError(
                msg,
            )
        return _parsing.extract_choice_result(choices[0])

    async def submit(
        self,
        batch_request: types.BatchRequest,
    ) -> str:
        """Submit a batch job to Fireworks AI.

        Returns:
            The batch ID string.

        Raises:
            ValueError: If the batch request has no consistent model.
        """
        if batch_request['model'] is None:
            msg = 'Fireworks requires same model for all'
            raise ValueError(msg)
        jsonl_path = _base.create_jsonl(
            self,
            batch_request,
        )
        try:
            return await _retry._retry_on_network_error(  # noqa: SLF001 - internal: package-private retry helper
                _do_submit,
                self._api,
                self._output_ids,
                batch_request,
                jsonl_path,
                provider_name=self.provider,
                max_retries=_constants.SUBMIT_MAX_RETRIES,
            )
        except Exception:
            logger.debug('Fireworks submit failed')
            raise
        finally:
            _base.cleanup_jsonl(jsonl_path)


async def _do_submit(
    api: _FireworksAPI,
    output_ids: dict[str, str],
    batch_request: types.BatchRequest,
    jsonl_path: Path,
) -> str:
    """Full Fireworks submission flow.

    Returns:
        The batch ID string.
    """
    uid = uuid.uuid4().hex[:8]
    ds_id = f'batch-input-{uid}'
    uid = uuid.uuid4().hex[:8]
    out_id = f'batch-output-{uid}'
    async with httpx.AsyncClient(
        timeout=_constants.HTTPX_LONG_TIMEOUT,
    ) as client:
        await api.create_dataset(client, ds_id)
        await api.upload_file(
            client,
            ds_id,
            jsonl_path,
        )
        await api.wait_dataset_ready(client, ds_id)
        batch_id = await _create_fw_job(
            api,
            client,
            batch_request,
            ds_id,
            out_id,
        )
    output_ids[batch_id] = out_id
    return batch_id


async def _create_fw_job(
    api: _FireworksAPI,
    client: httpx.AsyncClient,
    batch_request: types.BatchRequest,
    ds_id: str,
    out_id: str,
) -> str:
    """Create a Fireworks batch inference job.

    Returns:
        The batch job ID string.
    """
    model = batch_request['model']
    if not model.startswith('accounts/'):
        model = f'accounts/fireworks/models/{model}'
    uid = uuid.uuid4().hex[:8]
    job_id = f'batch-job-{uid}'
    resp = await client.post(
        (f'{_BASE_URL}/accounts/{api._account_id}/batchInferenceJobs'),  # noqa: SLF001 - internal: same-module class attribute
        headers=api.headers(),
        json={
            'displayName': f'Batch job {job_id}',
            'model': model,
            'inputDatasetId': (f'accounts/{api._account_id}/datasets/{ds_id}'),  # noqa: SLF001 - internal: same-module class attribute
            'outputDatasetId': (f'accounts/{api._account_id}/datasets/{out_id}'),  # noqa: SLF001 - internal: same-module class attribute
        },
        params={'batchInferenceJobId': job_id},
    )
    resp.raise_for_status()
    name = resp.json().get('name', '')
    return name.split('/')[-1] or job_id


async def _do_get_results(
    api: _FireworksAPI,
    output_ids: dict[str, str],
    batch_id: str,
) -> types.BatchResponse:
    """Fetch and parse Fireworks results.

    Returns:
        A BatchResponse with parsed results.

    Raises:
        ValueError: If the batch is not in a terminal state.
    """
    async with httpx.AsyncClient(
        timeout=_constants.HTTPX_SHORT_TIMEOUT,
    ) as client:
        job = await api.get_job(client, batch_id)
        raw = (job.get('state', '') or '').lower().removeprefix('job_state_')
        if raw not in _constants.TERMINAL_STATUSES:
            msg = f'Batch {batch_id} not terminal: {raw}'
            raise ValueError(msg)
        out_id = output_ids.get(batch_id) or (
            job.get('outputDatasetId', '').split(
                '/',
            )[-1]
            or None
        )
        downloaded = ([], [])
        if out_id:
            downloaded = await api.download_dataset(
                client,
                out_id,
            )
    return types.BatchResponse(
        batch_id=batch_id,
        status=_constants.STATUS_COMPLETED,
        results=downloaded[0],
        errors=downloaded[1] or None,
    )
