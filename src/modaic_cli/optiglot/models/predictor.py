"""RPC predictor and module models."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from modaic_cli.optiglot.models.schema import RPCLM
from modaic_cli.optiglot.models.schema import RPCSignature


class RPCPredict(BaseModel):
    """A single predictor with its signature, demos, and optional LM override."""

    signature: RPCSignature
    demos: list[dict[str, Any]] = []
    lm: RPCLM | None = None

    def deepcopy(self) -> RPCPredict:
        """Return a deep copy of this predictor."""
        return self.model_copy(deep=True)

    def as_reset(self) -> RPCPredict:
        """Return a copy with cleared lm and demos."""
        return self.model_copy(update={'lm': None, 'demos': []})


class RPCModule(BaseModel):
    """A module is a collection of predictors that are executed together."""

    named_predictors: dict[str, RPCPredict]

    @property
    def predictors(self) -> list[RPCPredict]:
        """Return all predictors as a list."""
        return list(self.named_predictors.values())

    def deepcopy(self) -> RPCModule:
        """Return a deep copy of this module."""
        return self.model_copy(deep=True)

    def reset_copy(self) -> RPCModule:
        """Return a deep copy with all predictors reset."""
        new_instance = self.deepcopy()

        for predictor_name in list(new_instance.named_predictors):
            new_instance.named_predictors[predictor_name] = (
                new_instance.named_predictors[predictor_name].as_reset()
            )

        return new_instance
