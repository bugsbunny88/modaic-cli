"""Bootstrap and vanilla few-shot optimization helpers."""

from __future__ import annotations

from typing import TYPE_CHECKING
from typing import Any


if TYPE_CHECKING:
    from modaic_cli.optiglot.models.predictor import RPCModule


def run_bootstrap(
    rpc_url: str | None,
    model: str,
    train_data: list[dict[str, Any]],
    val_data: list[dict[str, Any]] | None,
    optimizer_params: dict[str, int],
) -> dict[str, Any]:
    """Run BootstrapFewShot optimization via RPC or locally.

    Args:
        rpc_url: RPC server URL or None for local mode.
        model: LiteLLM model identifier.
        train_data: Training examples.
        val_data: Validation examples or None.
        optimizer_params: Dict with max_bootstrapped, max_labeled, max_rounds.

    Returns:
        Compiled output dict or local-mode summary dict.
    """
    if rpc_url:
        return _compile_bootstrap_rpc(rpc_url, train_data, val_data, optimizer_params)
    return _build_bootstrap_local(model, train_data, val_data, optimizer_params)


def run_vanilla(
    rpc_url: str | None,
    model: str,
    train_data: list[dict[str, Any]],
    num_examples: int,
) -> dict[str, Any]:
    """Run LabeledFewShot optimization via RPC or locally.

    Args:
        rpc_url: RPC server URL or None for local mode.
        model: LiteLLM model identifier.
        train_data: Training examples.
        num_examples: Number of examples per predictor.

    Returns:
        Compiled output dict or local-mode summary dict.
    """
    if rpc_url:
        return _compile_vanilla_rpc(rpc_url, train_data, num_examples)
    return _build_vanilla_local(model, train_data, num_examples)


def _fetch_rpc_student(rpc_url: str) -> RPCModule:
    """Fetch and validate the RPCModule from the server.

    Args:
        rpc_url: RPC server base URL.

    Returns:
        Validated RPCModule instance.
    """
    import requests

    from modaic_cli.optiglot.models.predictor import RPCModule
    from modaic_cli.optiglot.settings import configure

    timeout = 30
    configure(host_url=rpc_url)
    resp = requests.get(f'{rpc_url}/module', timeout=timeout)
    resp.raise_for_status()
    return RPCModule.model_validate(resp.json())


def _compile_bootstrap_rpc(
    rpc_url: str,
    train_data: list[dict[str, Any]],
    val_data: list[dict[str, Any]] | None,
    optimizer_params: dict[str, int],
) -> dict[str, Any]:
    """Compile a BootstrapFewShot optimizer via RPC.

    Returns:
        Compiled optimizer output as a dict.
    """
    from modaic_cli.optiglot.evaluator import Evaluator
    from modaic_cli.optiglot.optimizers.bootstrap import BootstrapFewShot

    student = _fetch_rpc_student(rpc_url)
    optimizer = BootstrapFewShot(
        max_bootstrapped_demos=optimizer_params['max_bootstrapped'],
        max_labeled_demos=optimizer_params['max_labeled'],
        max_rounds=optimizer_params['max_rounds'],
        evaluator=Evaluator(),
    )
    compiled = optimizer.compile(student, trainset=train_data, valset=val_data)
    return compiled.model_dump()


def _build_bootstrap_local(
    model: str,
    train_data: list[dict[str, Any]],
    val_data: list[dict[str, Any]] | None,
    optimizer_params: dict[str, int],
) -> dict[str, Any]:
    """Build a local-mode summary for BootstrapFewShot.

    Returns:
        Summary dict with optimizer configuration details.
    """
    import dspy

    dspy.configure(lm=dspy.LM(model))
    return {
        'status': 'ready',
        'optimizer': 'BootstrapFewShot',
        'model': model,
        'trainset_size': len(train_data),
        'valset_size': len(val_data) if val_data else 0,
        'max_bootstrapped_demos': optimizer_params['max_bootstrapped'],
        'max_labeled_demos': optimizer_params['max_labeled'],
        'max_rounds': optimizer_params['max_rounds'],
        'message': (
            'Local BootstrapFewShot configured. '
            'Use the Python API to compile with your DSPy program.'
        ),
    }


def _compile_vanilla_rpc(
    rpc_url: str,
    train_data: list[dict[str, Any]],
    num_examples: int,
) -> dict[str, Any]:
    """Compile a LabeledFewShot optimizer via RPC.

    Returns:
        Compiled optimizer output as a dict.
    """
    from modaic_cli.optiglot.evaluator import Evaluator
    from modaic_cli.optiglot.optimizers.vanilla import LabeledFewShot

    student = _fetch_rpc_student(rpc_url)
    optimizer = LabeledFewShot(k=num_examples, evaluator=Evaluator())
    compiled = optimizer.compile(student, trainset=train_data)
    return compiled.model_dump()


def _build_vanilla_local(
    model: str,
    train_data: list[dict[str, Any]],
    num_examples: int,
) -> dict[str, Any]:
    """Build a local-mode summary for LabeledFewShot.

    Returns:
        Summary dict with optimizer configuration details.
    """
    import dspy

    dspy.configure(lm=dspy.LM(model))
    return {
        'status': 'ready',
        'optimizer': 'LabeledFewShot',
        'model': model,
        'trainset_size': len(train_data),
        'k': num_examples,
        'message': (
            'Local LabeledFewShot configured. '
            'Use the Python API to compile with your DSPy program.'
        ),
    }
