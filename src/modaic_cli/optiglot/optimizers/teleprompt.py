"""Base teleprompter class for prompt optimization."""

from typing import Any

import requests

from modaic_cli.optiglot.evaluator import Evaluator
from modaic_cli.optiglot.models.predictor import RPCModule
from modaic_cli.optiglot.settings import settings


class RPCTeleprompter:
    """Base class for RPC-based prompt optimizers."""

    def __init__(self, evaluator: Evaluator | None = None, **kwargs: Any) -> None:  # noqa: ANN401 - generic: forwarded kwargs
        """Initialize the teleprompter."""
        self.evaluator = evaluator or Evaluator()
        self.kwargs = kwargs

    def compile(
        self,
        student: RPCModule,
        *,
        trainset: list[dict[str, Any]],
        valset: list[dict[str, Any]] | None = None,
        **kwargs: Any,  # noqa: ANN401 - generic: forwarded kwargs
    ) -> RPCModule:
        """Optimize the student program.

        Args:
            student: The student program to optimize.
            trainset: The training set to use for optimization.
            valset: The validation set to use for optimization.
            **kwargs: Additional keyword arguments for subclass implementations.

        Returns:
            The optimized student program.

        """
        raise NotImplementedError

    def compile_and_send(
        self,
        student: RPCModule,
        *,
        trainset: list[dict[str, Any]],
        valset: list[dict[str, Any]] | None = None,
        **kwargs: Any,  # noqa: ANN401 - generic: forwarded kwargs
    ) -> dict:
        """Compile the student program and send final module back to the server.

        Args:
            student: The student program to optimize.
            trainset: The training set to use for optimization.
            valset: The validation set to use for optimization.
            **kwargs: Additional keyword arguments forwarded to compile.

        Returns:
            The optimized student program.

        """
        compiled = self.compile(
            student,
            trainset=trainset,
            valset=valset,
            **kwargs,
        )

        response = requests.post(
            f'{settings.host_url}/send',
            json=compiled.model_dump(),
            timeout=60,
        )
        response.raise_for_status()
        return response.json()

    def compile_dspy(
        self,
        student: RPCModule,
        *,
        trainset: list[dict[str, Any]],
        valset: list[dict[str, Any]] | None = None,
        **kwargs: Any,  # noqa: ANN401 - generic: forwarded kwargs
    ) -> RPCModule:
        """Compile a DSPy program."""
        raise NotImplementedError

    def get_params(self) -> dict[str, Any]:
        """Get the parameters of the teleprompter.

        Returns:
            The parameters of the teleprompter.

        """
        return self.__dict__
