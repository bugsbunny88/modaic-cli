import typing
from pathlib import Path
from types import ModuleType

from modaic_cli.modaic.constants import EDITABLE_MODE
from modaic_cli.modaic.module_utils._introspection import is_builtin
from modaic_cli.modaic.module_utils._introspection import is_builtin_or_frozen
from modaic_cli.modaic.module_utils._introspection import is_external_package
from modaic_cli.modaic.module_utils._introspection import is_stdlib


MODAIC_PKG: typing.Final = 'modaic'
MODAIC_PKG_PREFIX: typing.Final = 'modaic.'


def _resolve_module_file(module: ModuleType) -> Path | None:
    """Return resolved path of module file, or None."""
    module_file = getattr(module, '__file__', None)
    if not module_file:
        return None
    try:
        return Path(module_file).resolve()
    except OSError:
        return None


def _is_candidate(
    name: str,
    module: ModuleType | None,
    seen: set[int],
) -> bool:
    """Check if module is a valid candidate for internal imports.

    Returns:
        True if the module is a valid candidate.
    """
    if module is None or id(module) in seen:
        return False
    seen.add(id(module))
    if is_builtin_or_frozen(module):
        return False
    return name != MODAIC_PKG and MODAIC_PKG_PREFIX not in name


def _should_skip(name: str, module_path: Path) -> bool:
    """Check if a module should be excluded from internal imports.

    Returns:
        True if the module should be skipped.
    """
    if is_builtin(name) or is_stdlib(name) or is_external_package(module_path):
        return True
    if not EDITABLE_MODE:
        return False
    return 'src/modaic' in module_path.as_posix().lower()
