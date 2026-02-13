"""GEPA optimization helpers."""

from __future__ import annotations

from typing import TYPE_CHECKING
from typing import Any


if TYPE_CHECKING:
    from pathlib import Path


_MISSING = object()


def run_gepa_optimization(
    config_path: Path,
    model: str | None,
    rpc_url: str | None,
) -> dict[str, Any]:
    """Run full GEPA optimization pipeline.

    Args:
        config_path: Path to the GEPA YAML config.
        model: Optional LM override.
        rpc_url: Optional RPC server URL.

    Returns:
        Dict with status and best_candidate.
    """
    import gepa as gepa_lib

    from modaic_cli.gepa.cli_logic import parse_simple_yaml

    cfg = parse_simple_yaml(str(config_path))
    kwargs = _build_gepa_kwargs(cfg, model, rpc_url)
    optimization = gepa_lib.optimize(**kwargs)
    formatted: dict[str, Any] = {
        'status': 'completed',
        'best_candidate': optimization.best_candidate,
    }
    if hasattr(optimization, 'score'):
        formatted['score'] = optimization.score
    return formatted


def _build_gepa_kwargs(
    cfg: dict[str, Any],
    model: str | None,
    rpc_url: str | None,
) -> dict[str, Any]:
    """Build the kwargs dict for gepa.optimize().

    Args:
        cfg: Parsed YAML config dict.
        model: Optional LM override.
        rpc_url: Optional RPC server URL.

    Returns:
        Complete kwargs dict for gepa.optimize().
    """
    from modaic_cli.gepa.adapter import RPCAdapter
    from modaic_cli.gepa.cli_logic import load_dataset as gepa_load_dataset

    base_url = rpc_url or cfg.get('adapter', {}).get(
        'base_url',
        _DEFAULT_BASE_URL,
    )
    kwargs: dict[str, Any] = {
        'seed_candidate': cfg.get('seed_candidate', {}),
        'trainset': gepa_load_dataset(cfg['trainset']),
        'valset': gepa_load_dataset(cfg['valset']),
        'adapter': RPCAdapter(base_url),
        'task_lm': model or cfg.get('task_lm', 'ollama/llama3.3'),
        'max_metric_calls': cfg.get('max_metric_calls', _MAX_METRIC_CALLS),
        'reflection_lm': cfg.get('reflection_lm', 'openai/gpt-5'),
    }
    _apply_optional_gepa_keys(cfg, kwargs)
    return kwargs


_MAX_METRIC_CALLS = 150
_DEFAULT_BASE_URL = 'http://localhost:8000'


def _apply_optional_gepa_keys(
    cfg: dict[str, Any],
    kwargs: dict[str, Any],
) -> None:
    """Copy recognized optional keys from cfg into kwargs.

    Args:
        cfg: Parsed YAML config dict.
        kwargs: Target kwargs dict to update.
    """
    for key in _OPTIONAL_GEPA_KEYS:
        cfg_value = cfg.get(key, _MISSING)
        if cfg_value is not _MISSING:
            kwargs[key] = cfg_value


_OPTIONAL_GEPA_KEYS = (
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
    'seed',
    'raise_on_exception',
    'val_evaluation_policy',
)
