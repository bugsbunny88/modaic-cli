"""RPC adapter for forwarding GEPA calls to a remote server."""

# Copyright (c) 2025 Lakshya A Agrawal and the GEPA contributors
# https://github.com/gepa-ai/gepa

from typing import Final

import requests
from gepa.core.adapter import EvaluationBatch
from gepa.core.adapter import GEPAAdapter

from modaic_cli.gepa.models import Example
from modaic_cli.gepa.models import Prediction
from modaic_cli.gepa.models import ReflectiveExample
from modaic_cli.gepa.models import Trace


_REQUEST_TIMEOUT_SECONDS: Final = 120


class RPCAdapter(GEPAAdapter[Example, Trace, Prediction]):
    """Forward GEPA calls to a remote server via HTTP.

    Allow implementing system logic in any language (e.g., a TypeScript server).
    """

    def __init__(self, base_url: str) -> None:
        """Initialize the adapter with a base URL."""
        self.base_url = base_url.rstrip('/')

    def evaluate(
        self,
        batch: list[Example],
        candidate: dict[str, str],
        capture_traces: bool = False,  # noqa: FBT001, FBT002 - matches GEPAAdapter interface
    ) -> EvaluationBatch[Trace, Prediction]:
        """Forward evaluation request to the remote server.

        Returns:
            Evaluation batch with traces and predictions.
        """
        response = requests.post(
            f'{self.base_url}/evaluate',
            json={
                'batch': batch,
                'candidate': candidate,
                'capture_traces': capture_traces,
            },
            timeout=_REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        payload = response.json()

        return EvaluationBatch[Trace, Prediction](**payload)

    def make_reflective_dataset(
        self,
        candidate: dict[str, str],
        eval_batch: EvaluationBatch[Trace, Prediction],
        components_to_update: list[str],
    ) -> dict[str, list[ReflectiveExample]]:
        """Forward reflective dataset construction request to the remote server.

        Returns:
            Mapping of component names to reflective examples.
        """
        # Convert EvaluationBatch to a dict for JSON serialization
        eval_batch_dict = {
            'outputs': eval_batch.outputs,
            'scores': eval_batch.scores,
            'trajectories': eval_batch.trajectories,
        }

        response = requests.post(
            f'{self.base_url}/make_reflective_dataset',
            json={
                'candidate': candidate,
                'eval_batch': eval_batch_dict,
                'components_to_update': components_to_update,
            },
            timeout=_REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        return response.json()
