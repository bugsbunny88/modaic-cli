import sys
import sysconfig
from importlib import util as importlib_util
from pathlib import Path
from types import ModuleType


def _safe_find_spec(module_name: str) -> object | None:
    """Safely find a module spec, returning None on failure.

    Returns:
        The module spec, or None if not found.
    """
    try:
        return importlib_util.find_spec(module_name)
    except (ValueError, ModuleNotFoundError, ImportError):
        return None


def _origin_in_stdlib(origin: str | None) -> bool:
    """Check if a module origin path is within the stdlib.

    Returns:
        True if the origin is inside the stdlib directory.
    """
    raw_origin = origin or ''
    stdlib_dir = Path(sysconfig.get_paths()['stdlib']).resolve()
    try:
        origin_path = Path(raw_origin).resolve()
    except OSError:
        return False
    return stdlib_dir in origin_path.parents or origin_path == stdlib_dir


def is_builtin(module_name: str) -> bool:
    """Check whether a module name refers to a built-in module.

    Returns:
        True if the module is built-in.
    """
    return module_name in sys.builtin_module_names


def is_stdlib(module_name: str) -> bool:
    """Check whether a module belongs to the standard library.

    Returns:
        True if the module is part of the stdlib.
    """
    spec = _safe_find_spec(module_name)
    if not spec:
        return False
    if spec.origin == 'built-in':
        return True
    return _origin_in_stdlib(spec.origin)


def is_builtin_or_frozen(mod: ModuleType) -> bool:
    """Check whether a module object is built-in or frozen.

    Returns:
        True if the module is built-in or frozen.
    """
    spec = getattr(mod, '__spec__', None)
    origin = getattr(spec, 'origin', None)
    name = getattr(mod, '__name__', None)
    return (name in sys.builtin_module_names) or (origin in {'built-in', 'frozen'})


def is_external_package(path: Path) -> bool:
    """Return True if the path is under site-packages or dist-packages."""
    parts = {part.lower() for part in path.parts}
    return 'site-packages' in parts or 'dist-packages' in parts


def get_internal_imports() -> dict[str, ModuleType]:
    """Return only internal modules currently loaded in sys.modules."""
    from modaic_cli.modaic.module_utils._import_filter import (  # noqa: PLC0415 - lazy: startup perf
        _is_candidate,
    )
    from modaic_cli.modaic.module_utils._import_filter import (  # noqa: PLC0415 - lazy: startup perf
        _resolve_module_file,
    )
    from modaic_cli.modaic.module_utils._import_filter import (  # noqa: PLC0415 - lazy: startup perf
        _should_skip,
    )

    internal: dict[str, ModuleType] = {}
    seen: set[int] = set()
    for name, module in list(sys.modules.items()):
        if _is_candidate(name, module, seen):
            module_path = _resolve_module_file(module)
            if module_path and not _should_skip(name, module_path):
                internal[name] = module
    return internal
