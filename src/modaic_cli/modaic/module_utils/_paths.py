import sys
import typing
from pathlib import Path


INIT_FILENAME: typing.Final = '__init__.py'


def copy_module_layout(
    base_dir: Path,
    name_parts: list[str],
) -> None:
    """Create ancestor package directories with __init__.py files."""
    current = base_dir
    for part in name_parts:
        current /= part
        current.mkdir(parents=True, exist_ok=True)
        init_file = current / INIT_FILENAME
        if not init_file.exists():
            init_file.touch()


def _module_path(instance: object) -> str:
    """Return a deterministic module path for the given instance.

    If the class module is __main__, derive a stable module name
    from the file system path instead.
    """
    from modaic_cli.modaic.module_utils._pyproject import (  # noqa: PLC0415 - lazy: startup perf
        resolve_project_root,
    )
    from modaic_cli.modaic.precompiled._config import (  # noqa: PLC0415 - lazy: startup perf
        PrecompiledConfig,
    )

    instance_cls = type(instance)
    if instance_cls is PrecompiledConfig:
        return 'modaic.PrecompiledConfig'
    module = sys.modules[instance_cls.__module__]
    module_path = str(
        Path(module.__file__).relative_to(resolve_project_root()).with_suffix(''),
    )
    dotted = module_path.replace(
        '\\' if sys.platform.startswith('win') else '/',
        '.',
    )
    return f'{dotted}.{instance_cls.__name__}'
