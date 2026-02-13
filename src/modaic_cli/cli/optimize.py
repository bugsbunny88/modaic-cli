"""modaic optimize [gepa|bootstrap|vanilla] commands."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import click
import typer

from modaic_cli.cli._data import load_dataset
from modaic_cli.cli._errors import handle_errors
from modaic_cli.cli._output import emit
from modaic_cli.cli._output import emit_error


_DEFAULT_LABELED_DEMOS = 16
_DEFAULT_EXAMPLES_PER_PREDICTOR = 16


@dataclass
class _OptimizeCtx:
    json_out: bool = False
    model: str = 'ollama/llama3.3'
    rpc_url: str | None = None


optimize_app = typer.Typer(
    name='optimize',
    help='Optimize prompts using various strategies.',
    no_args_is_help=True,
)


@optimize_app.callback()
def _optimize_common(
    ctx: typer.Context,
    json_out: bool = typer.Option(False, '--json', help='Output as JSON to stdout.'),
    model: str = typer.Option('ollama/llama3.3', help='LM to use (litellm format).'),
    rpc_url: str | None = typer.Option(
        None,
        '--rpc-url',
        help='Use RPC server instead of local execution.',
    ),
) -> None:
    """Set common options for all optimize subcommands."""
    ctx.obj = _OptimizeCtx(json_out=json_out, model=model, rpc_url=rpc_url)


@optimize_app.command()
@handle_errors()
def gepa(
    config: Path = typer.Option(..., help='Path to GEPA config YAML file.'),
) -> None:
    """Run GEPA (Genetic-Pareto) instruction evolution optimization.

    Raises:
        SystemExit: If config file is not found.
    """
    opt: _OptimizeCtx = click.get_current_context().obj
    if not config.exists():
        emit_error(f'Config file not found: {config}', use_json=opt.json_out)
        raise SystemExit(4)

    from modaic_cli.cli._optimize_helpers import run_gepa_optimization

    optimization_output = run_gepa_optimization(config, opt.model, opt.rpc_url)
    emit(optimization_output, use_json=opt.json_out)


@optimize_app.command()
@handle_errors()
def bootstrap(
    trainset: str = typer.Option(
        ...,
        help="Training data (JSONL, Parquet, HF name, or '-' for stdin).",
    ),
    valset: str | None = typer.Option(None, help='Validation data (same formats).'),
    max_bootstrapped: int = typer.Option(
        4,
        '--k',
        help='Max bootstrapped demos per predictor.',
    ),
    max_rounds: int = typer.Option(1, help='Max bootstrap rounds per example.'),
    max_labeled_demos: int = typer.Option(
        _DEFAULT_LABELED_DEMOS,
        help='Max labeled demos per predictor.',
    ),
) -> None:
    """Run BootstrapFewShot optimization."""
    opt: _OptimizeCtx = click.get_current_context().obj
    from modaic_cli.cli._optimize_helpers import run_bootstrap as execute_bootstrap

    train_data = load_dataset(trainset)
    val_data = load_dataset(valset) if valset else None
    bootstrap_output = execute_bootstrap(
        opt.rpc_url,
        opt.model,
        train_data,
        val_data,
        {
            'max_bootstrapped': max_bootstrapped,
            'max_labeled': max_labeled_demos,
            'max_rounds': max_rounds,
        },
    )
    emit(bootstrap_output, use_json=opt.json_out)


@optimize_app.command()
@handle_errors()
def vanilla(
    trainset: str = typer.Option(
        ...,
        help="Training data (JSONL, Parquet, HF name, or '-' for stdin).",
    ),
    num_examples: int = typer.Option(
        _DEFAULT_EXAMPLES_PER_PREDICTOR,
        '--k',
        help='Number of examples to include per predictor.',
    ),
) -> None:
    """Run LabeledFewShot (vanilla) optimization."""
    opt: _OptimizeCtx = click.get_current_context().obj
    from modaic_cli.cli._optimize_helpers import run_vanilla as execute_vanilla

    train_data = load_dataset(trainset)
    vanilla_output = execute_vanilla(
        opt.rpc_url,
        opt.model,
        train_data,
        num_examples,
    )
    emit(vanilla_output, use_json=opt.json_out)
