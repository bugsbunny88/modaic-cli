"""Evaluator for running rollouts against the optimization server."""

from __future__ import annotations

from logging import getLogger
from typing import TYPE_CHECKING
from typing import Any

import requests

from modaic_cli.optiglot.models.predictor import RPCModule
from modaic_cli.optiglot.models.rollout import RPCRolloutRequest
from modaic_cli.optiglot.models.rollout import RPCRolloutResponse
from modaic_cli.optiglot.settings import settings


if TYPE_CHECKING:
    import dspy

    from modaic_cli.optiglot.models.schema import RPCLM


logger = getLogger(__name__)

_ROLLOUT_TIMEOUT = 120


class Evaluator:
    """Evaluate candidate programs via RPC or local DSPy."""

    def __init__(self) -> None:
        """Initialize the evaluator."""
        self._dspy_module: dspy.Module | None = None
        self._dspy_metric: Any | None = None

    @property
    def dspy_module(self) -> dspy.Module | None:
        """The DSPy module used for evaluation."""
        return self._dspy_module

    @dspy_module.setter
    def dspy_module(self, module: dspy.Module) -> None:
        self._dspy_module = module

    @property
    def dspy_metric(self) -> Any | None:  # noqa: ANN401 - generic: wraps arbitrary DSPy metric callable
        """The DSPy metric used for evaluation."""
        return self._dspy_metric

    @dspy_metric.setter
    def dspy_metric(self, metric: Any) -> None:  # noqa: ANN401 - generic: wraps arbitrary DSPy metric callable
        self._dspy_metric = metric

    def evaluate(
        self,
        canidates: list[RPCModule] | RPCModule,
        devset: list[dict[str, Any]],
        *,
        trace: bool = False,
        lm: RPCLM | None = None,
    ) -> RPCRolloutResponse:
        """Evaluate a list of programs on a list of examples.

        Args:
            canidates: The programs to evaluate.
            devset: The examples to evaluate the programs on.
            trace: Whether to trace the rollout.
            lm: The language model to use for the rollout.

        Returns:
            The rollout response containing results for each candidate-example pair.

        """
        # Check if we should use local DSPy evaluation
        active_module = self._dspy_module or settings.dspy_module

        if active_module is not None:
            from harnesses.dspy.dspy_harness import (  # noqa: PLC0415 - lazy: optional dep
                evaluate as dspy_evaluate,
            )

            return dspy_evaluate(
                module=active_module,
                canidates=canidates,
                devset=devset,
                metric=self._dspy_metric,
                trace=trace,
                lm=lm,
            )

        if isinstance(canidates, RPCModule):
            canidates = [canidates]
        request = RPCRolloutRequest(
            canidates=canidates,
            examples=devset,
            trace=trace,
            lm=lm,
        )

        response = requests.post(
            f'{settings.host_url}/rollout',
            json=request.model_dump(),
            timeout=_ROLLOUT_TIMEOUT,
        )
        response.raise_for_status()
        return RPCRolloutResponse.model_validate(response.json())
