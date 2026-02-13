"""BootstrapFewShot optimizer for generating demonstrations via teacher rollouts."""

import hashlib
import json
import logging
import random
import threading
from dataclasses import dataclass
from typing import Any

import tqdm

from modaic_cli.optiglot.models.predictor import RPCModule
from modaic_cli.optiglot.models.schema import RPCLM
from modaic_cli.optiglot.optimizers.teleprompt import RPCTeleprompter
from modaic_cli.optiglot.optimizers.vanilla import LabeledFewShot


logger = logging.getLogger(__name__)

DemoMap = dict[str, list[dict[str, Any]]]


@dataclass(frozen=True)
class BootstrapConfig:
    """Immutable configuration for BootstrapFewShot optimizer."""

    metric_threshold: float | None = None
    max_bootstrapped_demos: int = 4
    max_labeled_demos: int = 16
    max_rounds: int = 1
    max_errors: int | None = None
    teacher_lm: RPCLM | None = None


def _extract_demos_from_trace(trace_steps: list) -> DemoMap:
    """Group trace steps into demos by predictor name.

    Returns:
        Mapping of predictor name to list of demo dicts.

    """
    name2demos: DemoMap = {}
    for step in trace_steps:
        if not step.prediction.output:
            continue
        demo = {
            'inputs': step.inputs,
            'outputs': step.prediction.output,
        }
        name2demos.setdefault(step.predictor_name, []).append(demo)
    return name2demos


def _select_demo_from_group(demos: list[dict[str, Any]]) -> dict[str, Any]:
    """Select one demo from a group using a stable hash-based coin flip.

    Returns:
        The selected demo dictionary.

    """
    if len(demos) == 1:
        return demos[0]

    demo_str = json.dumps(demos, sort_keys=True)
    hash_bytes = hashlib.md5(demo_str.encode(), usedforsecurity=False).digest()
    rng = random.Random(int.from_bytes(hash_bytes))  # noqa: S311 - deterministic shuffle for ML, not crypto
    if rng.randint(0, 1):
        return rng.choice(demos[:-1])
    return demos[-1]


def _strip_example_from_teacher(
    teacher: RPCModule,
    example: dict[str, Any],
) -> RPCModule:
    """Return a teacher copy with the given example removed from all demos."""
    teacher_copy = teacher.deepcopy()
    for predictor in teacher_copy.predictors:
        predictor.demos = [dd for dd in predictor.demos if dd != example]
    return teacher_copy


class BootstrapFewShot(RPCTeleprompter):
    """RPC BootstrapFewShot that delegates program execution to the server."""

    def __init__(
        self,
        config: BootstrapConfig | None = None,
        evaluator: Any | None = None,  # noqa: ANN401 - generic: wraps arbitrary evaluator
        **kwargs: Any,  # noqa: ANN401 - generic: forwarded kwargs
    ) -> None:
        """Initialize BootstrapFewShotRPC optimizer.

        Args:
            config: Bootstrap configuration parameters.
            evaluator: Optional evaluator instance.
            **kwargs: Forwarded to BootstrapConfig for convenience.

        """
        super().__init__(evaluator=evaluator)
        self._config = config or BootstrapConfig(**kwargs)
        self._error_count = 0
        self._error_lock = threading.Lock()

    def compile(
        self,
        student: RPCModule,
        *,
        trainset: list[dict[str, Any]],
        valset: list[dict[str, Any]] | None = None,
        **_kwargs: Any,  # noqa: ANN401 - generic: forwarded kwargs
    ) -> RPCModule:
        """Compile student program using bootstrapped demonstrations.

        Returns:
            The compiled student program with bootstrapped demos.

        """
        self._trainset = trainset
        self._valset = valset
        self._prepare_student_and_teacher(student)
        self._bootstrap()
        self._student = self._train()
        return self._student

    def _prepare_student_and_teacher(self, student: RPCModule) -> None:
        self._student = student.reset_copy()
        self._teacher = student.deepcopy()

        if self._config.max_labeled_demos > 0:
            teleprompter = LabeledFewShot(
                num_demos=self._config.max_labeled_demos,
            )
            self._teacher = teleprompter.compile(
                self._teacher.reset_copy(),
                trainset=self._trainset,
            )

        student_preds = self._student.named_predictors
        teacher_preds = self._teacher.named_predictors
        if len(student_preds) != len(teacher_preds):
            msg = 'Student and teacher must have the same number of predictors.'
            raise ValueError(msg)
        for name in student_preds:
            if name not in teacher_preds:
                msg = 'Student and teacher must have the same program structure.'
                raise ValueError(msg)
            if student_preds[name].signature != teacher_preds[name].signature:
                msg = f'Signature mismatch for predictor {name!r}.'
                raise ValueError(msg)

    def _bootstrap(self) -> None:
        """Bootstrap demonstrations by running teacher on training examples."""
        bootstrapped: set[int] = set()
        self._name2traces: DemoMap = {
            name: [] for name in self._student.named_predictors
        }

        for example_idx, example in enumerate(tqdm.tqdm(self._trainset)):
            if len(bootstrapped) >= self._config.max_bootstrapped_demos:
                break
            if any(
                self._bootstrap_one(example, ri)
                for ri in range(self._config.max_rounds)
            ):
                bootstrapped.add(example_idx)

        self._validation = [
            ex for idx, ex in enumerate(self._trainset) if idx not in bootstrapped
        ]
        random.Random(0).shuffle(self._validation)  # noqa: S311 - deterministic shuffle for ML, not crypto

    def _bootstrap_one(
        self,
        example: dict[str, Any],
        round_idx: int = 0,
    ) -> bool:
        """Attempt to bootstrap a single example by calling the server.

        Returns:
            True if the example was successfully bootstrapped.

        """
        teacher_copy = _strip_example_from_teacher(self._teacher, example)
        lm = self._config.teacher_lm
        if round_idx > 0 and lm is not None:
            lm = lm.model_copy(
                update={'rollout_id': round_idx, 'temperature': 1.0},
            )

        rollout = self._execute_rollout(teacher_copy, example, lm)
        if rollout is None:
            return False

        for pred_name, demos in rollout.items():
            self._name2traces[pred_name].append(
                _select_demo_from_group(demos),
            )
        return True

    def _execute_rollout(
        self,
        teacher_copy: RPCModule,
        example: dict[str, Any],
        lm: RPCLM | None,
    ) -> DemoMap | None:
        """Run teacher on example and return extracted demos or None.

        Returns:
            Extracted demo map if the rollout passes the metric, otherwise None.

        """
        try:
            response = self.evaluator.evaluate(
                canidates=[teacher_copy],
                devset=[example],
                trace=True,
                lm=lm,
            )
        except Exception:
            logger.exception('Error bootstrapping example')
            with self._error_lock:
                self._error_count += 1
                max_errs = self._config.max_errors
                if max_errs is not None and self._error_count >= max_errs:
                    raise
            return None

        entry = response.rollout_results[0] if response.rollout_results else None
        if not entry or entry.score is None or not entry.trace:
            return None

        threshold = self._config.metric_threshold
        passes = entry.score > 0 if threshold is None else entry.score >= threshold
        return _extract_demos_from_trace(entry.trace) if passes else None

    def _train(self) -> RPCModule:
        """Add bootstrapped and labeled demos to each predictor.

        Returns:
            The student program with demos assigned to each predictor.

        """
        rng = random.Random(0)  # noqa: S311 - deterministic shuffle for ML, not crypto
        raw_demos = self._validation

        for name, predictor in self._student.named_predictors.items():
            augmented = self._name2traces.get(name, [])[
                : self._config.max_bootstrapped_demos
            ]
            raw_demos = rng.sample(
                raw_demos,
                max(
                    0,
                    min(
                        self._config.max_labeled_demos - len(augmented),
                        len(raw_demos),
                    ),
                ),
            )
            predictor.demos = augmented + raw_demos

        return self._student
