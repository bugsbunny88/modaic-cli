"""LabeledFewShot optimizer that assigns training examples as demos."""

import random
from typing import Any

from modaic_cli.optiglot.models.predictor import RPCModule
from modaic_cli.optiglot.optimizers.teleprompt import RPCTeleprompter


class LabeledFewShot(RPCTeleprompter):
    """A Teleprompter that adds labeled examples to a predictor's prompt."""

    student: RPCModule
    trainset: list[dict[str, Any]]
    num_demos: int

    def __init__(self, num_demos: int = 16, evaluator: Any | None = None) -> None:  # noqa: ANN401 - generic: wraps arbitrary evaluator
        """Initialize LabeledFewShot.

        Args:
            num_demos: Number of examples to include in each predictor's prompt.
            evaluator: Optional evaluator instance.

        """
        super().__init__(evaluator=evaluator)
        self.num_demos = num_demos

    def compile(
        self,
        student: RPCModule,
        *,
        trainset: list[dict[str, Any]],
        valset: list[dict[str, Any]] | None = None,
        sample: bool = True,
        **_kwargs: Any,  # noqa: ANN401 - generic: forwarded kwargs
    ) -> RPCModule:
        """Compile the student program by adding labeled examples.

        Args:
            student: The student program to compile.
            trainset: The training set to use for examples.
            valset: Optional validation set, included for API parity.
            sample: Whether to sample examples randomly from the trainset.
            **kwargs: Additional keyword arguments.

        Returns:
            The compiled student program with demos assigned.

        """
        self.student = student.reset_copy()
        self.trainset = trainset
        self.valset = valset

        if len(self.trainset) == 0:
            return self.student

        rng = random.Random(0)  # noqa: S311 - deterministic shuffle for ML, not crypto
        demo_count = min(self.num_demos, len(self.trainset))

        for predictor in self.student.predictors:
            if sample:
                predictor.demos = rng.sample(self.trainset, demo_count)
            else:
                predictor.demos = self.trainset[:demo_count]

        return self.student
