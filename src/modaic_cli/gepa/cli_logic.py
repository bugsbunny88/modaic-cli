"""GEPA RPC CLI entry point and optimization runner."""

import argparse
import contextlib
import pathlib
from typing import Final
from typing import NamedTuple

import gepa
import requests
from datasets import load_dataset as hf_load_dataset

from modaic_cli.gepa._yaml_parser import parse_simple_yaml
from modaic_cli.gepa.adapter import RPCAdapter
from modaic_cli.gepa.models import Example


class _Defaults(NamedTuple):
    split: str = 'train'
    port: int = 8000
    max_metric_calls: int = 150
    reflection_lm: str = 'openai/gpt-5'
    finalize_timeout: int = 30


_DEFAULTS: Final = _Defaults()

_OPTIMIZE_EXTRA_KEYS: Final = (
    'candidate_selection_strategy',
    'skip_perfect_score',
    'batch_sampler',
    'reflection_minibatch_size',
    'perfect_score',
    'reflection_prompt_template',
    'module_selector',
    'use_merge',
    'max_merge_invocations',
    'merge_val_overlap_floor',
    'stop_callbacks',
    'logger',
    'run_dir',
    'use_wandb',
    'wandb_api_key',
    'wandb_init_kwargs',
    'use_mlflow',
    'mlflow_tracking_uri',
    'mlflow_experiment_name',
    'track_best_outputs',
    'display_progress_bar',
    'use_cloudpickle',
    'seed',
    'raise_on_exception',
    'val_evaluation_policy',
)


def load_dataset(path_or_name: str) -> list[Example]:
    """Load a dataset from a local file or HuggingFace path.

    Returns:
        List of example dicts.
    """
    extension_formats = {
        '.jsonl': 'json',
        '.json': 'json',
        '.parquet': 'parquet',
        '.arrow': 'arrow',
    }
    suffix = pathlib.Path(path_or_name).suffix
    fmt = extension_formats.get(suffix)
    if fmt:
        ds = hf_load_dataset(fmt, data_files=path_or_name, split=_DEFAULTS.split)
    else:
        ds = hf_load_dataset(path_or_name, split=_DEFAULTS.split)
    return ds.to_list()


def _run_optimization(config: dict, adapter: RPCAdapter) -> None:
    """Run GEPA optimization and post the result to /finalize."""
    settings = {
        'seed_candidate': config.get('seed_candidate', {}),
        'trainset': load_dataset(config['trainset']),
        'valset': load_dataset(config['valset']),
        'adapter': adapter,
        'task_lm': config.get('task_lm'),
        'max_metric_calls': config.get(
            'max_metric_calls',
            _DEFAULTS.max_metric_calls,
        ),
        'reflection_lm': config.get(
            'reflection_lm',
            _DEFAULTS.reflection_lm,
        ),
    }
    for key in _OPTIMIZE_EXTRA_KEYS:
        if key in config:
            settings[key] = config.get(key)
    gepa_result = gepa.optimize(**settings)
    finalize_url = f'{adapter.base_url}/finalize'
    finalize_payload = {
        'best_candidate': gepa_result.best_candidate,
        'results': {'score': getattr(gepa_result, 'score', None)},
    }
    with contextlib.suppress(requests.RequestException):
        requests.post(
            finalize_url,
            json=finalize_payload,
            timeout=_DEFAULTS.finalize_timeout,
        ).raise_for_status()


def main() -> None:
    """Entry point for the GEPA RPC CLI."""
    parser = argparse.ArgumentParser(description='GEPA RPC CLI')
    parser.add_argument(
        '--port',
        type=int,
        default=_DEFAULTS.port,
        help='Port of the TS server',
    )
    parser.add_argument(
        '--config',
        type=str,
        required=True,
        help='Path to the config.yaml',
    )
    args = parser.parse_args()
    if not pathlib.Path(args.config).exists():
        return
    config = parse_simple_yaml(args.config)
    adapter_url = config.get('adapter', {}).get(
        'base_url',
        f'http://localhost:{args.port}',
    )
    adapter = RPCAdapter(adapter_url)
    _run_optimization(config, adapter)


if __name__ == '__main__':
    main()
