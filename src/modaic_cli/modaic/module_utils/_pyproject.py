import typing
import warnings
from pathlib import Path

import tomlkit as tomlk


PYPROJECT_FILE: typing.Final = 'pyproject.toml'
UTF8: typing.Final = 'utf-8'


def resolve_project_root() -> Path:
    """Return the project root directory.

    Must be a directory containing a pyproject.toml file.

    Raises:
        FileNotFoundError: If pyproject.toml is not found.
    """
    pyproject_path = Path(PYPROJECT_FILE)
    if not pyproject_path.exists():
        msg = f'{PYPROJECT_FILE} not found in current directory'
        raise FileNotFoundError(
            msg,
        )
    return pyproject_path.resolve().parent


def is_path_ignored(
    target_path: Path,
    ignored_paths: list[Path],
) -> bool:
    """Return True if target_path is within any ignored path."""
    try:
        absolute_target = target_path.resolve()
    except OSError:
        return False
    return any(_path_matches(absolute_target, ignored) for ignored in ignored_paths)


def _path_matches(absolute_target: Path, ignored: Path) -> bool:
    """Check if absolute_target equals or is a child of ignored.

    Returns:
        True if the target matches or is under the ignored path.
    """
    if absolute_target == ignored:
        return True
    try:
        absolute_target.relative_to(ignored)
    except ValueError:
        return False
    return True


def _read_modaic_config(section: str, key: str) -> list:
    """Read a list from [tool.modaic.<section>] <key>.

    Returns:
        A list of values from the TOML config.
    """
    pyproject_path = Path(PYPROJECT_FILE)
    doc = tomlk.parse(pyproject_path.read_text(encoding=UTF8))
    modaic_cfg = doc.get('tool', {}).get('modaic', {})
    return modaic_cfg.get(section, {}).get(key, [])


def get_ignored_files() -> list[Path]:
    """Return absolute Paths that should be excluded from staging."""
    project_root = resolve_project_root()
    files = _read_modaic_config('exclude', 'files')
    excluded: list[Path] = []
    for entry in files:
        entry_path = Path(entry)
        if not entry_path.is_absolute():
            entry_path = project_root / entry_path
        if entry_path.exists():
            excluded.append(entry_path)
    return excluded


def get_extra_paths() -> list[Path]:
    """Return extra files and folders to include in staging."""
    project_root = resolve_project_root()
    files = _read_modaic_config('include', 'files')
    included: list[Path] = []
    for entry in files:
        resolved = _resolve_extra_entry(entry, project_root)
        if resolved is not None:
            included.append(resolved)
    return included


def _resolve_extra_entry(
    entry: str,
    project_root: Path,
) -> Path | None:
    """Resolve a single extra path entry.

    Returns:
        The resolved Path, or None if invalid.
    """
    entry_path = Path(entry)
    if entry_path.is_absolute():
        resolved = entry_path.resolve()
        try:
            resolved.relative_to(project_root.resolve())
        except ValueError:
            warnings.warn(
                f'{resolved} will not be bundled because'
                ' it is not inside the current working directory',
                stacklevel=4,
            )
            return None
        entry_path = resolved
    else:
        entry_path = project_root / entry_path
    if entry_path.resolve().exists():
        return entry_path
    return None
