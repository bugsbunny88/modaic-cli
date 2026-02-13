import importlib
import json
import sys
import typing
from functools import lru_cache
from pathlib import Path

from modaic_cli.modaic.constants import MODAIC_HUB_CACHE
from modaic_cli.modaic.precompiled._config import PrecompiledConfig
from modaic_cli.modaic.precompiled._program import PrecompiledProgram
from modaic_cli.modaic.precompiled._retriever import Retriever


DEFAULT_REV: typing.Final = 'main'


def _resolve_local_path(repo_dir: Path, class_path: str) -> str:
    """Add local repo to sys.path and return class path.

    Returns:
        The unchanged class path string.
    """
    repo_dir_str = str(repo_dir)
    if repo_dir_str not in sys.path:
        sys.path.insert(0, repo_dir_str)
    return class_path


def _resolve_hub_path(class_path: str, hub_path: str, rev: str) -> str:
    """Add hub cache to sys.path and return full dotted path.

    Returns:
        The fully qualified dotted module path.
    """
    cache_str = str(MODAIC_HUB_CACHE.parent)
    if cache_str not in sys.path:
        sys.path.insert(0, cache_str)
    cache_name = MODAIC_HUB_CACHE.name
    parent_mod = hub_path.replace('/', '.')
    return f'{cache_name}.{parent_mod}.{rev}.{class_path}'


@lru_cache
def _load_dynamic_class(
    repo_dir: Path,
    class_path: str,
    hub_path: str | None = None,
    rev: str = DEFAULT_REV,
) -> type[PrecompiledConfig | PrecompiledProgram | Retriever]:
    """Load a class from a repository directory and class path.

    Args:
      repo_dir: Absolute path to a local repository directory.
      class_path: Dotted path to the target class.
      hub_path: Path to the repo on modaic hub (if hub repo).
      rev: The revision to load.

    Returns:
      The resolved class object.
    """
    if class_path == 'modaic.PrecompiledConfig':
        return PrecompiledConfig
    if hub_path is None:
        full_path = _resolve_local_path(repo_dir, class_path)
    else:
        full_path = _resolve_hub_path(class_path, hub_path, rev)
    module_name, _, attr_name = full_path.rpartition('.')
    return getattr(importlib.import_module(module_name), attr_name)


def _missing_auto_classes_msg(
    auto_name: str,
    hub_path: str | None,
    repo_dir: Path,
) -> str:
    """Build error message for missing auto_classes.json.

    Returns:
        The formatted error message string.
    """
    location = hub_path or str(repo_dir)
    return (
        f'Failed to load {auto_name},'
        f' auto_classes.json not found in {location},'
        ' if this is your repo, make sure you'
        ' push_to_hub() with `with_code=True`'
    )


def _missing_auto_key_msg(
    auto_name: str,
    hub_path: str | None,
    repo_dir: Path,
) -> str:
    """Build error message for missing auto class key.

    Returns:
        The formatted error message string.
    """
    location = hub_path or str(repo_dir)
    return (
        f'{auto_name} not found in'
        f' {location}/auto_classes.json.'
        ' Please check that the'
        ' auto_classes.json file is correct.'
    )


def load_auto_class(
    repo_dir: Path,
    auto_name: str,
    hub_path: str | None = None,
    rev: str = DEFAULT_REV,
) -> type[PrecompiledConfig | PrecompiledProgram | Retriever]:
    """Load a class from the auto_classes.json file.

    Args:
        repo_dir: The loaded local repository directory.
        auto_name: The auto class name (AutoConfig, AutoProgram, etc).
        hub_path: Path to the repo on modaic hub (if hub repo).
        rev: The revision to load.

    Returns:
        The resolved class object.

    Raises:
        FileNotFoundError: If auto_classes.json is not found.
        KeyError: If the auto class name is not in auto_classes.json.
    """
    auto_classes_path = repo_dir / 'auto_classes.json'
    if not auto_classes_path.exists():
        raise FileNotFoundError(
            _missing_auto_classes_msg(auto_name, hub_path, repo_dir),
        )
    auto_classes = json.loads(
        auto_classes_path.read_text(encoding='utf-8'),
    )
    auto_class_path = auto_classes.get(auto_name)
    if not auto_class_path:
        raise KeyError(
            _missing_auto_key_msg(auto_name, hub_path, repo_dir),
        ) from None
    resolved_dir = repo_dir.parent.parent if hub_path else repo_dir
    return _load_dynamic_class(
        resolved_dir,
        auto_class_path,
        hub_path=hub_path,
        rev=rev,
    )
