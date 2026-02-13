"""modaic batch [submit|status|results] commands."""

from __future__ import annotations

import asyncio

import typer

from modaic_cli.cli._data import load_dataset
from modaic_cli.cli._errors import handle_errors
from modaic_cli.cli._output import emit


batch_app = typer.Typer(
    name='batch',
    help='Manage batch processing jobs.',
    no_args_is_help=True,
)


@batch_app.command()
@handle_errors()
def submit(
    predictor: str = typer.Option(
        ...,
        help="DSPy predictor signature (e.g., 'question -> answer').",
    ),
    inputs: str = typer.Option(
        ...,
        help="Input data (JSONL, Parquet, HF name, or '-' for stdin).",
    ),
    model: str | None = typer.Option(
        None,
        help='LM model (provider inferred from prefix, e.g. openai/gpt-4o-mini).',
    ),
    json_out: bool = typer.Option(False, '--json', help='Output as JSON to stdout.'),
) -> None:
    """Submit a batch processing job."""
    import dspy

    from modaic_cli.modaic.batch.batch import submit_batch_job

    input_data = load_dataset(inputs)

    lm_model = model or 'openai/gpt-4o-mini'
    lm = dspy.LM(lm_model)
    dspy.configure(lm=lm)

    pred = dspy.Predict(predictor)
    batch_id = asyncio.run(submit_batch_job(pred, input_data))

    emit(
        {
            'status': 'submitted',
            'batch_id': batch_id,
            'model': lm_model,
            'provider': lm_model.split('/')[0],
        },
        use_json=json_out,
    )


@batch_app.command()
@handle_errors()
def status(
    batch_id: str = typer.Argument(help='Batch job ID.'),
    provider: str = typer.Option('openai', help='Batch provider.'),
    json_out: bool = typer.Option(False, '--json', help='Output as JSON to stdout.'),
) -> None:
    """Check the status of a batch job."""
    from modaic_cli.modaic.batch.batch import aget_batch_status

    job_status, progress = asyncio.run(aget_batch_status(batch_id, provider))

    emit(
        {
            'batch_id': batch_id,
            'status': job_status,
            'progress': progress,
            'provider': provider,
        },
        use_json=json_out,
    )


@batch_app.command(name='results')
@handle_errors()
def fetch_results(
    batch_id: str = typer.Argument(help='Batch job ID.'),
    provider: str = typer.Option('openai', help='Batch provider.'),
    json_out: bool = typer.Option(False, '--json', help='Output as JSON to stdout.'),
) -> None:
    """Retrieve results from a completed batch job."""
    from modaic_cli.modaic.batch.batch import aget_batch_results

    batch_response = asyncio.run(aget_batch_results(batch_id, provider))

    output = {
        'batch_id': batch_response.batch_id,
        'status': batch_response.status,
        'result_count': len(batch_response.results),
        'results': batch_response.results,
    }
    if batch_response.errors:
        output['errors'] = batch_response.errors

    emit(output, use_json=json_out)
