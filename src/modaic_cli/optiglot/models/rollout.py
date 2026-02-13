"""Rollout request, response, and result models."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field

from modaic_cli.optiglot.models.predictor import RPCModule
from modaic_cli.optiglot.models.schema import RPCLM


class Prediction(BaseModel):
    """A prediction is the outcome of a single predictor's execution."""

    model_config = ConfigDict(populate_by_name=True)
    output: Any | None
    error_type: str | None = Field(default=None, alias='errorType')
    error_message: str | None = Field(default=None, alias='errorMessage')
    error_traceback: str | None = Field(default=None, alias='errorTraceback')


class RPCRolloutRequest(BaseModel):
    """Request to roll out a program or candidate programs.

    Attributes:
        canidates: The candidate programs to roll out. (Usually just one.)
        examples: The examples to roll out the programs on.
        trace: Whether to trace the rollout.
        lm: The language model to use for the rollout if you would like
            to change the model settings during optimization.

    """

    canidates: list[RPCModule]
    examples: list[dict[str, Any]]
    trace: bool = False
    lm: RPCLM | None = None


class RPCTraceStep(BaseModel):
    """Represents a single predictor's execution within a program's forward pass."""

    predictor_name: str
    inputs: dict[str, Any]
    prediction: Prediction


class RPCUsage(BaseModel):
    """Tracks token consumption for the rollout."""

    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


class RPCRolloutResult(BaseModel):
    """The outcome of running ONE candidate on ONE example."""

    example: dict[str, Any]
    prediction: Prediction
    # The numeric value from the metric function run on the server
    score: float | None = None
    feedback: str | None = None
    # The sequence of predictor calls (essential for Bootstrap/MIPRO/etc.)
    trace: list[RPCTraceStep] | None = None
    usage: RPCUsage | None = None


class RPCRolloutResponse(BaseModel):
    """Aggregate response containing all rollout results."""

    rollout_results: list[RPCRolloutResult] = Field(alias='results')

    model_config = ConfigDict(populate_by_name=True)

    @property
    def total_usage(self) -> RPCUsage | None:
        """Return combined token usage across all rollout results."""
        if not self.rollout_results:
            return None
        prompt_tokens = sum(
            entry.usage.prompt_tokens for entry in self.rollout_results if entry.usage
        )
        completion_tokens = sum(
            entry.usage.completion_tokens
            for entry in self.rollout_results
            if entry.usage
        )
        total_tokens = sum(
            entry.usage.total_tokens for entry in self.rollout_results if entry.usage
        )
        return RPCUsage(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
        )


RPCMetric = Callable[[dict[str, Any], Prediction], float]
